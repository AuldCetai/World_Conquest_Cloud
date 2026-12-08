"""Pipeline contract tests: fake stage work, real persistence/hashes/failures."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from tools import regional_pipeline as pipeline


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ('maps/world_1400/province_polygons.json', 'data/shared.json', 'tools/helper.py'):
            path = self.root / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_text('{}')
        self.job = dict(schema=1, id='fixture', release='v999', map='world_1400',
                        regions=[dict(name='Test', country='Canada', count_ratio=.8)], add_barriers=False)
        self.work = pipeline.workspace(self.root, self.job)
        pipeline.initialize(self.root, self.job)
        self.calls = []

    def stage(self, command, **kwargs):
        self.assertIsInstance(command, list)
        self.assertEqual(kwargs['cwd'], self.root)
        self.assertNotIn('shell', kwargs)
        step = command[-1]; self.calls.append(step)
        candidate = self.work / 'candidate/maps/world_1400/province_polygons.json'
        if step not in pipeline.READ_ONLY:
            pipeline.write_json(candidate, dict(stage=step))
            pipeline.write_json(self.work / 'candidate/report.json',
                                dict(source_sha256=pipeline.digest(self.root/'maps/world_1400/province_polygons.json')))
        else:
            prefix = 'pixels' if step == 'gpu' else 'validation'
            suffix = '_geometry' if step == 'geometry' else ''
            pipeline.write_json(self.work / f'evidence/{step}/{prefix}_v999_world_1400{suffix}.json',
                                dict(passed=True, candidate_sha256=pipeline.digest(candidate),
                                     source_sha256=pipeline.digest(self.root/'maps/world_1400/province_polygons.json')))
        return SimpleNamespace(returncode=0)

    def test_completed_work_is_reused_and_gpu_is_deferred(self):
        pipeline.run(self.root, self.job, 'repair', self.stage)
        self.assertEqual(self.calls, list(pipeline.STEPS[:3]))
        pipeline.run(self.root, self.job, execute=self.stage)
        self.assertEqual(self.calls, list(pipeline.STEPS[:-1]))
        pipeline.run(self.root, self.job, execute=self.stage)
        self.assertEqual(self.calls, list(pipeline.STEPS[:-1]))
        pipeline.run(self.root, self.job, 'gpu', self.stage)
        self.assertEqual(self.calls, list(pipeline.STEPS))

    def test_failed_or_interrupted_mutator_is_not_replayed(self):
        with self.assertRaises(RuntimeError):
            pipeline.run(self.root, self.job, 'author', lambda *a, **k: SimpleNamespace(returncode=7))
        with self.assertRaisesRegex(ValueError, 'failed/interrupted'):
            pipeline.run(self.root, self.job, execute=self.stage)
        self.assertFalse(self.calls)

    def test_changes_to_shared_catalogue_invalidate_checkpoint(self):
        (self.root/'data/shared.json').write_text('{"edited":1}')
        with self.assertRaisesRegex(ValueError, 'Source campaign'):
            pipeline.run(self.root, self.job, execute=self.stage)

    def test_changed_candidate_or_code_is_never_silently_reused(self):
        pipeline.run(self.root, self.job, 'author', self.stage)
        candidate = self.work/'candidate/maps/world_1400/province_polygons.json'
        original = candidate.read_bytes(); candidate.write_text('changed')
        with self.assertRaisesRegex(ValueError, 'Checkpoint files'):
            pipeline.run(self.root, self.job, execute=self.stage)
        candidate.write_bytes(original); (self.root/'tools/helper.py').write_text('changed')
        with self.assertRaisesRegex(ValueError, 'Backend code'):
            pipeline.run(self.root, self.job, execute=self.stage)

    def test_bad_evidence_does_not_complete_stage(self):
        def stale(command, **kwargs):
            result = self.stage(command, **kwargs)
            if command[-1] == 'geometry':
                path = self.work/'evidence/geometry/validation_v999_world_1400_geometry.json'
                data = json.loads(path.read_text()); data['candidate_sha256'] = 'old'; pipeline.write_json(path,data)
            return result
        with self.assertRaisesRegex(ValueError, 'stale hash-bound'):
            pipeline.run(self.root, self.job, 'geometry', stale)
        state = json.loads((self.work/'state.json').read_text())
        self.assertEqual(state['active'], 'geometry')
        self.assertNotIn('bake', self.calls)

    def test_read_only_failure_can_retry_without_repeating_geometry(self):
        pipeline.run(self.root, self.job, 'validate', self.stage)
        def fail(command, **kwargs):
            self.stage(command, **kwargs)
            return SimpleNamespace(returncode=1)
        with self.assertRaises(RuntimeError):pipeline.run(self.root, self.job, 'gpu', fail)
        pipeline.retry_check(self.root, self.job)
        pipeline.run(self.root, self.job, 'gpu', self.stage)
        self.assertEqual(self.calls.count('author'),1)
        self.assertEqual(self.calls.count('gpu'),2)
        self.assertTrue(list((self.work/'failed_checks').iterdir()))

    def test_retry_cannot_accept_changed_geometry_or_reset_mutator(self):
        with self.assertRaises(RuntimeError):
            pipeline.run(self.root,self.job,'author',lambda *a,**k:SimpleNamespace(returncode=1))
        with self.assertRaisesRegex(ValueError,'Only failed read-only'):
            pipeline.retry_check(self.root,self.job)

    def test_simultaneous_run_cannot_enter_same_job(self):
        (self.work/'run.lock').touch()
        with self.assertRaisesRegex(ValueError, 'running'):
            pipeline.run(self.root, self.job, execute=self.stage)
        self.assertFalse(self.calls)

    def test_bad_job_definition_and_overwrite_rejected(self):
        path=self.root/'definition.json'
        for change in ({'id':'../escape'}, {'release':'../v232'}, {'map':'japan_1400'},
                       {'regions':[dict(name='bad/path',country='Canada')]},
                       {'regions':[dict(name='Canada',country='Canada',count_ratio=0)]},
                       {'regions':[dict(name='Canada',country='Canada',bounds=[-180,90,180,-90])] } ):
            value = dict(self.job, **change); pipeline.write_json(path,value)
            with self.assertRaises(ValueError): pipeline.load_job(path)
        with self.assertRaisesRegex(ValueError, 'already exists'):
            pipeline.initialize(self.root, self.job)

    def test_custom_regions_use_requested_ratio_and_reject_overlap(self):
        from shapely.geometry import box
        from tools import regional_rebuild_v231 as backend
        rows={f'WLD-{i:06d}':['id','Land',str(i), '1'] for i in range(1,6)}
        rows['water']=['water','Ocean','1','1']
        document=SimpleNamespace(map_id='world_1400',rows=rows)
        with patch.object(backend,'REGION_SPECS',[dict(name='Custom',country='Test',count_ratio=.8)]):
            members, counts, targets=backend.select_regions(document, {'Test':box(0,0,6,2)})
            self.assertEqual((len(members),counts,targets),(5,{'Custom':5},{'Custom':4}))
        with patch.object(backend,'REGION_SPECS',[dict(name='A',country='Test'),dict(name='B',country='Test')]):
            with self.assertRaisesRegex(ValueError, 'Overlapping'):
                backend.select_regions(document, {'Test':box(0,0,6,2)})

    def test_real_worker_keeps_disabled_barrier_stage_in_its_job(self):
        # Exercise the actual subprocess/import/path adapter without authoring
        # live geometry or mistaking synthetic work for map acceptance.
        repo = Path(__file__).resolve().parents[1]
        job_path = self.work/'job.json'
        report_path = self.work/'candidate/report.json'
        report = dict(release='v999',map='world_1400')
        pipeline.write_json(report_path,report)
        completed = subprocess.run([sys.executable,
                                    str(repo/'tools/regional_pipeline_worker.py'),
                                    str(job_path),'barriers'],cwd=self.root,
                                   capture_output=True,text=True,check=False)
        self.assertEqual(completed.returncode,0,completed.stderr)
        self.assertIn('disabled by job',completed.stdout)
        self.assertEqual(json.loads(report_path.read_text()),report)
        self.assertTrue((self.work/'evidence/barriers').is_dir())

    def test_release_package_excludes_new_job_workspaces(self):
        from tools import package_release
        hidden=self.root/'validation_current/regional_jobs/job/candidate/maps/data.json'
        hidden.parent.mkdir(parents=True);hidden.write_text('{}')
        public=self.root/'tools/rebuild_jobs/job.json';public.parent.mkdir(parents=True);public.write_text('{}')
        with patch.object(package_release,'ROOT',self.root):
            self.assertFalse(package_release.included(hidden))
            self.assertTrue(package_release.included(public))


if __name__ == '__main__': unittest.main()
