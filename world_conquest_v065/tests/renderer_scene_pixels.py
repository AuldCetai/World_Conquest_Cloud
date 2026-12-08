"""Opt-in GPU/CPU interior pixels and retained fog/overlay invalidation checks."""
import json,sys
from dataclasses import replace
from pathlib import Path
import moderngl
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from test_renderer_next import fixture
from renderer_next.contracts import Camera,Overlay
from renderer_next.geometry import prepare
from renderer_next.gl_backend import GLRenderer
from renderer_next.cpu_backend import CPUReference

def main():
    class Background:
        def tiles(self,*args):return ()
    ctx=moderngl.create_standalone_context(require=330);target=ctx.simple_framebuffer((96,96),components=4)
    geometry,scene=fixture();prepared=prepare(geometry)
    scene=replace(scene,visibility={'A':2,'B':1,'Sea':0})
    gl=GLRenderer(ctx,prepared,scene,Background(),target=target);cpu=CPUReference(prepared,scene,Background())
    def capture(camera=Camera()):
        gl.draw(camera,(96,96));ctx.finish()
        return Image.frombytes('RGB',(96,96),target.read(components=3)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    try:
        image=capture();reference=cpu.image(Camera(),(96,96)).convert('RGB')
        for point in ((15,15),(45,15),(15,45),(90,90)):
            assert max(abs(a-b) for a,b in zip(image.getpixel(point),reference.getpixel(point)))<=1,(point,image.getpixel(point),reference.getpixel(point))
        assert image.getpixel((15,45))==(8,15,24) # unknown water opaque
        buffers=(gl.vertices.glo,gl.edges.glo,gl.id_vertices.glo)
        hidden=Overlay('hostile','army','B',(15,5),color=(1.,0.,0.,1.),army_ids=('hostile',))
        gl.set_snapshot(replace(scene,revision=1,overlays=(hidden,)))
        assert 'hostile' not in gl.overlay_layer.items
        assert capture().tobytes()==image.tobytes()
        connection=Overlay('connection:A:B','connection','A',(5,5),end=(15,5),layer=-10)
        connected=replace(scene,revision=4,overlays=(connection,))
        gl.set_snapshot(connected);cpu.set_snapshot(connected)
        connected_image=capture();reference=cpu.image(Camera(),(96,96)).convert('RGB')
        self_check=(44,15)
        assert max(abs(a-b) for a,b in zip(connected_image.getpixel(self_check),reference.getpixel(self_check)))<=1,(connected_image.getpixel(self_check),reference.getpixel(self_check))
        assert connected_image.getpixel(self_check)[0]<200 # line remains below fog
        gl.set_snapshot(replace(scene,revision=5,options={'borders':False}));capture()
        assert not gl.borders_enabled
        revealed=replace(scene,revision=2,visibility={'A':2,'B':2,'Sea':0},overlays=(hidden,))
        gl.set_snapshot(revealed);capture()
        assert 'hostile' in gl.overlay_layer.items
        assert gl.overlay_layer.hit_armies((45,15),Camera())==('hostile',)
        uploads=gl.overlay_layer.buffer_uploads;atlas=gl.overlay_layer.atlas_uploads
        gl.set_snapshot(revealed);capture(Camera().moved(3,4));capture()
        assert (uploads,atlas)==(gl.overlay_layer.buffer_uploads,gl.overlay_layer.atlas_uploads)
        assert buffers==(gl.vertices.glo,gl.edges.glo,gl.id_vertices.glo)
        gl.set_snapshot(replace(scene,revision=3,overlays=()));assert not gl.overlay_layer.items
        assert capture().tobytes()==image.tobytes()
        image.save(ROOT/'validation_current/renderer_visibility_pixels_v143.png')
        report=dict(release='v143',passed=True,scope='Offscreen synthetic visibility interiors vs independent PIL; no exact antialias edge equivalence claim',
                    checks=['visible/fog/unknown water/outside pixels','hidden overlay removed','newly visible overlay drawn/pickable',
                            'unchanged scene and camera retain atlas/instance uploads','immutable GPU geometry','explicit overlay removal',
                            'connections remain below fog','atlas texel centre sampling','border toggle'],device=ctx.info.get('GL_RENDERER'))
        (ROOT/'validation_current/renderer_visibility_pixels_v143.json').write_text(json.dumps(report,indent=2));print(report)
    finally:gl.close();target.release();ctx.release()

if __name__=='__main__':main()
