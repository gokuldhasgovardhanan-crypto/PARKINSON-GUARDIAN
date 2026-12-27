import os,re,time,pathlib
from playwright.sync_api import sync_playwright
BASE=os.getenv('PG_TEST_URL','http://127.0.0.1:8765')
OUT=pathlib.Path(os.getenv('PG_TEST_OUTPUT','/tmp/pg-browser'));OUT.mkdir(parents=True,exist_ok=True)
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.getenv('PG_CHROMIUM','/usr/bin/chromium'),headless=True,args=['--no-sandbox'])
 page=b.new_page(viewport={'width':1440,'height':900});errors=[]
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto(BASE,wait_until='networkidle');page.screenshot(path=str(OUT/'login.png'),full_page=True)
 page.get_by_role('button',name='Sign in to research workspace').click();page.get_by_text('Welcome, Asha.').wait_for(timeout=15000);page.screenshot(path=str(OUT/'overview.png'),full_page=True)
 page.get_by_role('button',name='Open my motion monitor').click()
 page.get_by_label('Signal scenario').select_option('impact_pattern')
 page.get_by_role('button',name='Record one window').click();page.get_by_text('Recorded: Impact-like pattern').wait_for(timeout=15000)
 page.get_by_label('Simulate connection loss').check();page.get_by_role('button',name='Record one window').click();page.get_by_text('Synthetic window queued locally').wait_for(timeout=5000)
 assert page.get_by_text('1 pending local windows').is_visible()
 page.get_by_label('Simulate connection loss').uncheck();page.get_by_text('1 queued synthetic windows synced').wait_for(timeout=15000)
 page.get_by_role('button',name='My activity history').click();page.get_by_text('Recorded event history').wait_for();page.get_by_label('Synthetic event note').first.fill('Synthetic bench check');page.get_by_role('button',name='Save note').first.click();page.get_by_text('Note saved').wait_for()
 assert not page.get_by_role('button',name='Model evaluation').is_visible()
 page.get_by_role('button',name='Sign out').click();page.get_by_label('Research profile').wait_for();assert page.request.get(BASE+'/api/me').status==401;page.get_by_label('Research profile').select_option('caregiver');page.get_by_role('button',name='Sign in to research workspace').click()
 page.get_by_text('Welcome, Caregiver demo.').wait_for(timeout=10000);page.get_by_role('button',name='Review events').click();page.get_by_text('What does this record mean?').first.click();page.get_by_text('What was recorded').first.wait_for();page.get_by_role('button',name='Mark reviewed').first.click();page.get_by_text('Acknowledgement recorded').wait_for(timeout=10000);page.screenshot(path=str(OUT/'caregiver.png'),full_page=True)
 page.set_viewport_size({'width':390,'height':844});page.get_by_role('button',name='Care overview').click();page.get_by_text('Caregiver at a glance').wait_for();page.screenshot(path=str(OUT/'mobile.png'),full_page=True)
 assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth+2'), 'mobile horizontal overflow'
 page.set_viewport_size({'width':1440,'height':900});page.get_by_role('button',name='Sign out').click();page.get_by_label('Research profile').select_option('clinician');page.get_by_role('button',name='Sign in to research workspace').click();page.get_by_role('button',name='Model evaluation').click();page.get_by_text('Held-out confusion matrix').wait_for();page.screenshot(path=str(OUT/'model.png'),full_page=True);page.get_by_role('button',name='Sign out').click();page.get_by_label('Research profile').select_option('admin');page.get_by_role('button',name='Sign in to research workspace').click();page.get_by_text('Operations access').wait_for();assert not page.get_by_text('Recent events').is_visible();page.screenshot(path=str(OUT/'admin.png'),full_page=True);assert not errors, errors
 print('BROWSER SMOKE: patient login, synthetic CNN inference, offline queue replay, timeline note, model metadata, caregiver acknowledgement and mobile layout PASS')
 b.close()
