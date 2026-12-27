"""Verify immutable news files; a raw HTTP 503 is not proof of wrong Git content.

The only fallback is the same authenticated GitHub repository and branch already
used by the workflow. Verify the remote revision and every file byte-for-byte.
No fallback on authorization, rate limiting, missing files or byte mismatches.
"""
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

RAW='https://raw.githubusercontent.com/Mike05102/crypto-intelligence'
BRANCH='refs/heads/news-index'
FILES=('official-news.json','news-edition.json','market-posts.json')
COMMIT=re.compile(r'[0-9a-f]{40}')
ART=re.compile(r'market-post-art/top3-[0-9]+-[0-9a-f]{16}\.png')

def git(target,*args):
    return subprocess.run(['git','-C',str(target),*args],check=True,stdout=subprocess.PIPE,timeout=20).stdout

def pinned_raw(revision,path,expected):
    url=f'{RAW}/{revision}/{path}'
    with urlopen(Request(url,headers={'User-Agent':'Crypto-Intelligence-News-Release-Check/1.0'}),timeout=15) as response:
        if response.url!=url or response.status!=200:
            raise ValueError('Unexpected immutable raw response')
        if response.read(len(expected)+1)!=expected:
            raise ValueError(f'Immutable raw content mismatch: {path}')

def verify(target,revision):
    target=Path(target)
    if not COMMIT.fullmatch(revision) or git(target,'rev-parse','HEAD').decode().strip()!=revision:
        raise ValueError('Local revision mismatch')
    post=json.loads((target/'market-posts.json').read_bytes())
    image=(post.get('image') or {}).get('path')
    if image is not None and (not isinstance(image,str) or not ART.fullmatch(image)):
        raise ValueError('Unexpected image path')
    paths=FILES+((image,) if image else ())
    expected={p:(target/p).read_bytes() for p in paths}
    try:
        for path,body in expected.items():
            pinned_raw(revision,path,body)
    except HTTPError as e:
        if e.code!=503:
            raise
        # This is a service outage, not an access-control failure. Do not retry
        # raw or select another account/service. Fetch the same existing ref once.
        print('::warning::Immutable GitHub raw returned HTTP503; checking the same pushed revision via existing Git transport.')
        git(target,'fetch','--no-tags','--depth=1','origin',BRANCH)
        remote=git(target,'rev-parse','FETCH_HEAD').decode().strip()
        if remote!=revision:
            raise ValueError('Fetched news branch is not the exact published revision')
        for path,body in expected.items():
            if git(target,'show',f'{remote}:{path}')!=body:
                raise ValueError(f'Immutable remote Git content mismatch: {path}')
        print(f'Verified {len(paths)} immutable files in fetched Git revision {revision}; public delivery still requires separate checks.')
        return 'git-503'
    print(f'Verified {len(paths)} immutable raw files at {revision}.')
    return 'raw'

if __name__=='__main__':
    target,revision,receipt=sys.argv[1:]
    mode=verify(target,revision)
    Path(receipt).write_text(mode+'\n',encoding='ascii')
