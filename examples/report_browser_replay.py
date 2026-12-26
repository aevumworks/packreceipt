"""Exercise an actual portable PackReceipt report in an installed Chrome browser."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
PATHS=['A\rB.txt','A\nB.txt','A\tB.txt','A B.txt','A\u202eB.txt']
SPELLINGS=[r'A\rB.txt',r'A\nB.txt',r'A\tB.txt','A B.txt',r'A\u202eB.txt']


def fixture(root):
    if os.name != 'posix':
        raise ValueError('POSIX filename fixture required')
    out=root/'build'
    subprocess.run([sys.executable,str(ROOT/'scripts'/'build_release.py'),'--out-dir',str(out)],
                   cwd=ROOT,check=True,capture_output=True,timeout=60)
    apps=list(out.glob('*.pyz'))
    if len(apps)!=1: raise ValueError('expected one built zipapp')
    app=apps[0]; old=root/'old'; new=root/'new';old.mkdir();new.mkdir()
    for folder in (old,new): (folder/'unchanged.txt').write_bytes(b'unchanged')
    for name in PATHS:(new/name).write_bytes(b'x')
    def command(*args, expected):
        r=subprocess.run([sys.executable,'-I',str(app),*map(str,args)],cwd=root,capture_output=True,text=True,timeout=30)
        if r.returncode!=expected: raise RuntimeError('unexpected portable CLI exit: '+r.stderr)
    before,after=root/'old.json',root/'new.json'
    command('scan',old,'--out',before,expected=0);command('scan',new,'--out',after,expected=0)
    report,receipt=root/'report.html',root/'receipt.json'
    command('compare',before,after,'--html',report,'--json',receipt,expected=1)
    result=json.loads(receipt.read_text(encoding='utf-8'))
    if result['counts']['added']!=5 or result['counts']['unchanged']!=1:
        raise ValueError('unexpected file receipt counts')
    if {r['after']['path'] for r in result['files'] if r['status']=='added'}!=set(PATHS):
        raise ValueError('file paths changed before presentation')
    return report,receipt


def browser_replay(report,browser,driver):
    from selenium import webdriver
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.common.by import By
    options=webdriver.ChromeOptions();options.binary_location=browser
    for arg in ('--headless','--disable-background-networking','--no-first-run','--window-size=1000,720'):
        options.add_argument(arg)
    with webdriver.Chrome(service=Service(driver),options=options) as session:
        session.set_page_load_timeout(20);session.get(report.resolve().as_uri())
        def visible():
            return [r for r in session.find_elements(By.CSS_SELECTOR,'.file-row') if r.is_displayed()]
        def counter():return session.find_element(By.ID,'visible-count').text
        assert len(visible())==5 and counter()=='shown 5 of 6'
        search=session.find_element(By.ID,'search'); observed=[]
        for query in SPELLINGS:
            search.clear();search.send_keys(query)
            rows=visible();assert len(rows)==1 and counter()=='shown 1 of 6',query
            label=rows[0].find_element(By.CSS_SELECTOR,'summary .file-path > span').text
            assert label==query,(query,label)
            assert rows[0].get_attribute('data-search')==query.casefold()
            rows[0].find_element(By.CSS_SELECTOR,'summary').click()
            assert rows[0].get_property('open') is True
            assert query in rows[0].find_element(By.CSS_SELECTOR,'.file-details').text
            rows[0].find_element(By.CSS_SELECTOR,'summary').click()
            observed.append({'query':query,'label':label,'count':len(rows)})
        search.clear();search.send_keys('no-such-file')
        assert len(visible())==0 and session.find_element(By.ID,'empty').is_displayed()
        search.clear()
        # Explicit button click updates the actual shipped script, irrespective
        # of whether the browser dispatches an input event on clearing.
        all_button=session.find_element(By.CSS_SELECTOR,'button[data-filter="all"]');all_button.click()
        assert all_button.get_attribute('aria-pressed')=='true'
        assert len(visible())==6 and counter()=='shown 6 of 6'
        changes=session.find_element(By.CSS_SELECTOR,'button[data-filter="changes"]');changes.click()
        assert changes.get_attribute('aria-pressed')=='true'
        assert len(visible())==5 and counter()=='shown 5 of 6'
        return {'chrome':session.capabilities.get('browserVersion'),'initial_changes':5,
                'query_hits':observed,'no_match':0,'all_files':6,'changes_again':5}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser',default='google-chrome');parser.add_argument('--driver',default='chromedriver')
    parser.add_argument('--fixture-only',action='store_true',help='build and validate CLI fixture, do not claim browser execution')
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        report,receipt=fixture(Path(folder)); snapshots={p:p.read_bytes() for p in (report,receipt)}
        if args.fixture_only:
            print(json.dumps({'fixture_verified':True,'browser_executed':False}));return
        browser,driver=shutil.which(args.browser),shutil.which(args.driver)
        if not browser or not driver:parser.exit(2,'installed Chrome and matching ChromeDriver required\n')
        output=browser_replay(report,browser,driver)
        assert snapshots=={p:p.read_bytes() for p in snapshots}
        print(json.dumps(output,ensure_ascii=True,indent=2))


if __name__=='__main__':main()
