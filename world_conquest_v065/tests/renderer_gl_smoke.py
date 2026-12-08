"""Opt-in offscreen GL checks; no desktop viewer or legacy performance claim."""
import json,sys
from dataclasses import replace
from pathlib import Path
import moderngl
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from test_renderer_next import fixture
from renderer_next.geometry import prepare
from renderer_next.gl_backend import GLRenderer
from renderer_next.contracts import Camera

def main():
    class EmptyBackground:
        def tiles(self,*args):return ()
    ctx=moderngl.create_standalone_context(require=330)
    geometry,snapshot=fixture();prepared=prepare(geometry)
    target=ctx.simple_framebuffer((96,96),components=4)
    renderer=GLRenderer(ctx,prepared,snapshot,EmptyBackground(),target=target)
    def image():
        renderer.draw(Camera(),(96,96));ctx.finish()
        return Image.frombytes('RGB',(96,96),target.read(components=3)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    try:
        before=image();buffers=(renderer.vertices.glo,renderer.edges.glo)
        assert before.getpixel((18,15))[0]>before.getpixel((18,15))[2]
        occupied=replace(snapshot.appearances['A'],controller='BLUE',controller_color=snapshot.appearances['B'].color)
        renderer.update({'A':occupied});after=image()
        # Interior of stripe, avoiding floating-point modulo discontinuities.
        assert after.getpixel((18,15))[2]>after.getpixel((18,15))[0]
        assert before.getpixel((45,15))==after.getpixel((45,15))
        assert before.getpixel((9,15))==after.getpixel((9,15))
        assert renderer.palette_uploads==1
        assert buffers==(renderer.vertices.glo,renderer.edges.glo)
        assert renderer.prepared is prepared
        after.save(ROOT/'validation_current/renderer_gl_smoke_v143.png')
        report=dict(scope='Offscreen96x96 synthetic two-land/one-water GL shader/palette smoke; not viewer/map acceptance or speed benchmark',
                    passed=True,device=ctx.info.get('GL_RENDERER'),version=ctx.version_code,
                    checks=['owner color','occupation stripe','unchanged neighbour','unchanged owner stripe gap','retained GPU geometry'])
        (ROOT/'validation_current/renderer_gl_smoke_v143.json').write_text(json.dumps(report,indent=2))
        print(json.dumps(report,indent=2))
    finally:
        renderer.close();target.release();ctx.release()

if __name__=='__main__':main()
