import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from ci.news_immutable import verify,FILES,BRANCH
REV='a'*40
class ImmutableVerification(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.target=Path(self.tmp.name)
        for name in FILES:
            (self.target/name).write_text('{}')
        self.image='market-post-art/top3-123-0123456789abcdef.png'
        (self.target/'market-post-art').mkdir()
        (self.target/self.image).write_bytes(b'png')
        (self.target/'market-posts.json').write_text(json.dumps({'image':{'path':self.image}}))
    def tearDown(self):self.tmp.cleanup()
    def git(self,target,*args):
        if args[:2]==('rev-parse','HEAD') or args[:2]==('rev-parse','FETCH_HEAD'):return REV.encode()+b'\n'
        if args[0]=='fetch':return b''
        if args[0]=='show':return (self.target/args[1].split(':',1)[1]).read_bytes()
        raise AssertionError(args)
    def test_normal_checks_each_file_once(self):
        with patch('ci.news_immutable.git',side_effect=self.git) as git,patch('ci.news_immutable.pinned_raw') as raw:
            self.assertEqual(verify(self.target,REV),'raw')
            self.assertEqual(raw.call_count,4)
            self.assertEqual(git.call_count,1)
    def test_503_fetch_same_revision_once_and_every_blob(self):
        err=HTTPError('https://example.invalid',503,'Service unavailable',{},None)
        with patch('ci.news_immutable.git',side_effect=self.git) as git,patch('ci.news_immutable.pinned_raw',side_effect=err) as raw:
            self.assertEqual(verify(self.target,REV),'git-503')
            self.assertEqual(raw.call_count,1)
            git.assert_any_call(self.target,'fetch','--no-tags','--depth=1','origin',BRANCH)
            self.assertEqual(sum(c.args[1]=='fetch' for c in git.call_args_list),1)
            self.assertEqual(sum(c.args[1]=='show' for c in git.call_args_list),4)
    def test_other_httperrors_never_fallback(self):
        for code in (401,403,404,429,500):
            err=HTTPError('https://example.invalid',code,'error',{},None)
            with patch('ci.news_immutable.git',side_effect=self.git) as git,patch('ci.news_immutable.pinned_raw',side_effect=err):
                with self.assertRaises(HTTPError):verify(self.target,REV)
                self.assertEqual(git.call_count,1)
    def test_raw_mismatch_no_fallback(self):
        with patch('ci.news_immutable.git',side_effect=self.git) as git,patch('ci.news_immutable.pinned_raw',side_effect=ValueError('mismatch')):
            with self.assertRaises(ValueError):verify(self.target,REV)
            self.assertEqual(git.call_count,1)
    def test_wrong_commit_or_remote_file_fails(self):
        err=HTTPError('https://example.invalid',503,'unavailable',{},None)
        for wrong in ('revision','blob'):
            def git(target,*args):
                if wrong=='revision' and args==('rev-parse','FETCH_HEAD'):return b'b'*40
                if wrong=='blob' and args[0]=='show':return b'other'
                return self.git(target,*args)
            with patch('ci.news_immutable.git',side_effect=git),patch('ci.news_immutable.pinned_raw',side_effect=err):
                with self.assertRaises(ValueError):verify(self.target,REV)

    def test_real_git_transport_fixture_with_simulated_503(self):
        import subprocess
        repo=self.target/'local-repo';remote=self.target/'local-remote.git'
        subprocess.run(['git','init','-q','--bare',str(remote)],check=True)
        subprocess.run(['git','init','-q',str(repo)],check=True)
        for path in (*FILES,self.image):
            dest=repo/path
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes((self.target/path).read_bytes())
        subprocess.run(['git','-C',str(repo),'add','.'],check=True)
        subprocess.run(['git','-C',str(repo),'-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','fixture'],check=True)
        subprocess.run(['git','-C',str(repo),'remote','add','origin',remote.as_uri()],check=True)
        subprocess.run(['git','-C',str(repo),'push','-q','origin','HEAD:'+BRANCH],check=True)
        revision=subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD']).decode().strip()
        err=HTTPError('https://example.invalid',503,'unavailable',{},None)
        with patch('ci.news_immutable.pinned_raw',side_effect=err):
            self.assertEqual(verify(repo,revision),'git-503')
