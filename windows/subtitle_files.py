"""Lossless-timing subtitle translation. Only dialogue text is passed to the translator."""
from __future__ import annotations
import re
from pathlib import Path

_TAG = re.compile(r'(<[^>\r\n]+>|\{[^}\r\n]+\}|\\[Nnh]|&(?:#\d+|#x[0-9a-fA-F]+|[a-zA-Z]+);)')
_TIME = re.compile(r'^\s*(?:\d{1,3}:)?\d{2}:\d{2}[,.]\d{3}\s+-->\s+(?:\d{1,3}:)?\d{2}:\d{2}[,.]\d{3}(?:\s.*)?$')
_EXT = {'.srt','.vtt','.ass','.ssa','.txt'}

def decode_subtitles(data):
    if data.startswith((b'\xff\xfe',b'\xfe\xff')):return data.decode('utf-16')
    try:return data.decode('utf-8-sig')
    except UnicodeDecodeError:return data.decode('cp1250')

def translate_document(text, extension, translate, cancelled=lambda:False, progress=lambda a,b:None):
    """Keep structural lines, tags, line endings, timestamps and ASS dialogue fields intact."""
    ext=extension.lower(); ext=ext if ext.startswith('.') else '.'+ext
    if ext not in _EXT:raise ValueError('Nieobsługiwany format napisów.')
    bom='\ufeff' if text.startswith('\ufeff') else ''; text=text[len(bom):]
    lines=text.splitlines(keepends=True); jobs=[]; in_events=False; fields=None; in_cue=False; skip_block=False
    def body(x):return x.rstrip('\r\n')
    for n,line in enumerate(lines):
        s=body(line); prefix=''
        if ext in ('.srt','.vtt'):
            if not s.strip():in_cue=False;skip_block=False
            elif ext==".vtt" and not in_cue and re.match(r"^(NOTE(?:\s|$)|STYLE$|REGION$)",s):skip_block=True
            elif skip_block:continue
            elif _TIME.fullmatch(s):in_cue=True
            elif in_cue:jobs.append((n,prefix,s))
        elif ext in ('.ass','.ssa'):
            if s.strip().startswith('['):in_events=s.strip().lower()=='[events]';fields=None
            if not in_events:continue
            if s.lower().startswith('format:'):
                fields=[f.strip().lower() for f in s.split(':',1)[1].split(',')]
            elif s.lower().startswith('dialogue:'):
                if not fields or fields[-1]!='text':raise ValueError('ASS/SSA wymaga pola Text na końcu sekcji Events/Format.')
                offset=s.index(':')+1; data=s[offset:].split(',',len(fields)-1)
                if len(data)!=len(fields):raise ValueError('Niekompletny wiersz Dialogue.')
                value=data[-1]
                if re.search(r'\{[^}]*\\p[1-9]',value):continue # vector drawings, not text
                prefix=s[:len(s)-len(value)];jobs.append((n,prefix,value))
        elif s.strip():jobs.append((n,'',s))
    if not jobs:raise ValueError('Nie znaleziono tekstu napisów do przetłumaczenia.')
    cache={}
    def one(s):
        if cancelled():raise InterruptedError('Anulowano')
        pieces=_TAG.split(s); result=[]
        for i,piece in enumerate(pieces):
            if i%2 or not piece.strip():result.append(piece);continue
            leading=piece[:len(piece)-len(piece.lstrip())];trailing=piece[len(piece.rstrip()):]
            content=piece.strip()
            if content not in cache:
                if cancelled():raise InterruptedError('Anulowano')
                translated=translate(content)
                if not translated or not translated.strip():raise ValueError('Pusta odpowiedź tłumacza')
                cache[content]=' '.join(translated.splitlines()).strip()
            result.append(leading+cache[content]+trailing)
        return ''.join(result)
    for i,(n,prefix,value) in enumerate(jobs,1):
        if cancelled():raise InterruptedError('Anulowano')
        ending=lines[n][len(body(lines[n])):];lines[n]=prefix+one(value)+ending;progress(i,len(jobs))
    return bom+''.join(lines)

def read_subtitle(path):
    path=Path(path)
    if path.stat().st_size>8*1024*1024:raise ValueError('Plik przekracza 8 MB.')
    return decode_subtitles(path.read_bytes())
