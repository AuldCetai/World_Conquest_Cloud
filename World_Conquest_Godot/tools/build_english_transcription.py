"""Build the English display-only romanization table using Unicode decomposition.

No campaign files, identifiers or other-language catalogues are rewritten.
Run offline when extending authored names; runtime needs no Python package.
"""
import json
from pathlib import Path
import unicodedata as u

ROOT=Path(__file__).resolve().parents[1]


def build():
    base=dict(zip('АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ',
                  ['A','B','V','G','D','E','Yo','Zh','Z','I','Y','K','L','M','N','O','P','R','S','T','U','F','Kh','Ts','Ch','Sh','Shch','','Y','','E','Yu','Ya']))
    base.update(dict(zip('ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ',
                         ['A','B','G','D','E','Z','E','Th','I','K','L','M','N','X','O','P','R','S','T','Y','Ph','Ch','Ps','O'])))
    base.update({'Đ':'D','Ð':'D','Þ':'Th','Æ':'Ae','Œ':'Oe','Ø':'O','Ł':'L','Ħ':'H','Ŋ':'Ng','Ŧ':'T','Ə':'E','ẞ':'SS','ß':'ss','ı':'i','ſ':'s','ς':'s','Ґ':'G','Є':'Ye','І':'I','Ї':'Yi','Ў':'U','Ө':'O','Ү':'U','Ӏ':'I'})
    for key,value in list(base.items()):base.setdefault(key.lower(),value.lower())
    chars={}
    for code in range(0x110000):
        c=chr(code)
        if code<128:continue
        if 0x300<=code<=0x36f:chars[c]='';continue
        if not c.isalpha():continue
        decomposition=u.normalize('NFKD',c)
        plain=''
        for part in decomposition:
            if u.combining(part):continue
            plain+=part if ord(part)<128 else base.get(part,part)
        if plain.isascii() and plain!=c:chars[c]=plain
    # Explicit non-decomposing letters take precedence over compatibility forms.
    chars.update(base)
    path=ROOT/'data/localization/english_transcription.json'
    path.write_text(json.dumps({'schema':1,'unicode_version':u.unidata_version,
        'notes':'English display letters only. UI symbols/punctuation are retained. Add authored word overrides for scripts requiring contextual transcription.',
        'characters':chars,'words':{}},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Wrote',len(chars),'character mappings')
if __name__=='__main__':build()
