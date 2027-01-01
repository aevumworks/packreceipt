import unittest
from git_object_lock_review import approve,review

URI="file:///approved/local-package"
A="a"*40
B="b"*64

def plan(fmt,rev):
    return {"local-package":{"locator":URI,"object_format":fmt,"revision":rev}}

def lock(rev,uri=URI,name="local-package"):
    return f'[[package]]\nname="{name}"\nversion="1"\nsource={{git="{uri}#{rev}"}}\n'.encode()


class GitObjectLockTests(unittest.TestCase):
    def test_formats(self):
        for fmt,rev in (("sha1",A),("sha256",B)):
            self.assertTrue(review(plan(fmt,rev),lock(rev))["matched"])

    def test_wrong_format(self):
        self.assertFalse(review(plan("sha256",B),lock(A))["matched"])
        self.assertFalse(review(plan("sha1",A),lock(B))["matched"])
        with self.assertRaises(ValueError): approve(plan("sha256",A))

    def test_uri_and_roster(self):
        self.assertFalse(review(plan("sha1",A),lock(A,URI+"-other"))["matched"])
        self.assertFalse(review(plan("sha1",A),lock(A,name="wrong"))["matched"])
        self.assertFalse(review(plan("sha1",A),b'[[package]]\nname="virtual"\nsource={virtual="."}\n')["matched"])

    def test_duplicate(self):
        with self.assertRaises(ValueError):review(plan("sha1",A),lock(A)+lock(A,name="local_package"))

    def test_exact_commit_locator(self):
        p=plan("sha256",B)
        p["local-package"]["locator"]=URI+"?rev="+B
        self.assertTrue(review(p,lock(B,URI+"?rev="+B))["matched"])
        self.assertFalse(review(p,lock(B,URI+"?rev="+A))["matched"])
