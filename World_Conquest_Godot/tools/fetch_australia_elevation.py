"""Download the public Mapzen elevation grid for the Australian survey."""
from pathlib import Path
import concurrent.futures, time, urllib.request, math, sys

def tiles():
    # 111.5-154.5 E, 9.5-44.5 S plus one pixel bilinear apron.
    def row(lat):
        return math.floor(64*(1+math.asinh(math.tan(math.radians(lat)))/math.pi))
    for y in range(row(9.4),row(44.6)+1):
        for x in range(103,120):
            yield x,y

def download(folder):
    folder.mkdir(exist_ok=True, parents=True)
    def get(xy):
        x,y=xy
        p=folder/f'{x}-{y}.png'
        if p.is_file():return
        for attempt in range(4):
            try:
                url=f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/7/{x}/{y}.png'
                with urllib.request.urlopen(url,timeout=18) as response:
                    data=response.read()
                    source=response.headers.get('x-amz-meta-x-imagery-sources','')
                if data[:8]!=b'\x89PNG\r\n\x1a\n':raise ValueError('Not terrain data')
                p.with_suffix('.txt').write_text(source)
                p.write_bytes(data)
                return
            except OSError:
                if attempt==3: raise
                time.sleep(1+attempt)
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        for i,_ in enumerate(pool.map(get,tiles()),1):
            if i%50==0:print(i,flush=True)
    print('Tiles',len(list(tiles())))
if __name__=='__main__': download(Path(sys.argv[1]))
