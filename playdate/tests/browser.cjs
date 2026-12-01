const {chromium}=require('playwright');
const path=require('node:path'),os=require('node:os');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.PLAYDATE_CHROME||'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',headless:true});
 const context=await browser.newContext({viewport:{width:1440,height:1050}});
 const page=await context.newPage(),errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.goto('http://127.0.0.1:8001');
 await page.getByRole('button',{name:'New here? Create an account'}).click();
 await page.getByLabel('User ID').fill('browser-parent-'+Date.now());await page.getByLabel('Password',{exact:true}).fill('BrowserDemo!2026');
 await page.getByRole('button',{name:'Create account',exact:true}).click();
 await page.getByLabel('Nickname').fill('Sam');await page.getByLabel('Age',{exact:true}).fill('8');await page.getByRole('button',{name:'Add profile',exact:true}).click();
 await page.getByRole('heading',{name:'Coming up for Sam'}).waitFor();
 await page.screenshot({path:path.join(os.tmpdir(),'little-plans-overview.png'),fullPage:true});
 await page.getByRole('button',{name:'Connections',exact:true}).click();
 await page.getByRole('button',{name:'Add demo friend and find times'}).click();
 await page.getByRole('heading',{name:'Times that work together'}).waitFor();
 const demo=await page.evaluate(()=>conversation.demo);
 await page.locator('.time-option').first().click();
 await page.getByLabel('Meeting place',{exact:true}).first().fill('Maple Park playground');
 await page.getByLabel('A little note',{exact:true}).first().fill('Bring scooters');
 await page.getByRole('button',{name:'Review invitation',exact:true}).first().click();
 await page.getByRole('heading',{name:'One little check before we send.'}).waitFor();
 await page.screenshot({path:path.join(os.tmpdir(),'little-plans-planner.png'),fullPage:true});
 await page.reload();
 // Conversations are loaded when the user returns to the planner after refresh.
 await page.getByRole('button',{name:'Plan with AI',exact:true}).click();
 await page.getByRole('button',{name:'Approve and send invitation',exact:true}).waitFor();
 await page.getByRole('button',{name:'Approve and send invitation',exact:true}).click();
 await page.getByRole('button',{name:'Invitations',exact:true}).click();
 await page.getByText('Waiting for the other parent to accept.',{exact:true}).waitFor();
 // A second parent receives and accepts it, reserving both calendars.
 const recipient=await browser.newContext({viewport:{width:1440,height:1000}}),other=await recipient.newPage();
 await other.goto('http://127.0.0.1:8001');await other.getByLabel('User ID').fill(demo.username);await other.getByLabel('Password',{exact:true}).fill(demo.password);await other.getByRole('button',{name:'Sign in',exact:true}).click();
 await other.getByRole('button',{name:/^Invitations/}).click();await other.getByRole('button',{name:'Accept playdate',exact:true}).click();
 await other.locator('.pill.accepted').waitFor();
 await page.getByRole('button',{name:'Calendar',exact:true}).click();
 await page.getByText('Playdate · Maple Park playground',{exact:true}).waitFor();
 // Calendar import and mobile navigation remain usable.
 const tomorrow=new Date(Date.now()+86400000);const stamp=d=>d.toISOString().replace(/[-:]/g,'').replace(/\.\d{3}/,'');const finish=new Date(tomorrow.getTime()+3600000);
 await page.locator('#calendar').setInputFiles({name:'demo.ics',mimeType:'text/calendar',buffer:Buffer.from(`BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:Soccer practice\nDTSTART:${stamp(tomorrow)}\nDTEND:${stamp(finish)}\nEND:VEVENT\nEND:VCALENDAR`)});
 await page.getByText('Soccer practice',{exact:true}).waitFor();
 await page.getByRole('button',{name:'Plan with AI',exact:true}).click();
 await page.getByText('Week 3 demo scenarios',{exact:true}).click();await page.getByRole('button',{name:'Recover from a conflict',exact:true}).click();
 await page.locator('.time-option').first().click();await page.getByLabel('Meeting place',{exact:true}).first().fill('Demo Park');await page.getByRole('button',{name:'Review invitation',exact:true}).first().click();
 await page.getByRole('button',{name:'Demo: make this time busy before approval'}).click();await page.getByRole('button',{name:'Approve and send invitation',exact:true}).click();await page.getByRole('button',{name:'Find fresh times',exact:true}).click();await page.locator('.time-option').first().waitFor();
 // Sample calendar entries are labeled, idempotent, removable, and never send invitations.
 await page.getByRole('button',{name:'Calendar',exact:true}).click();
 const beforeSamples=await page.evaluate(()=>({events:state.events.map(e=>e.id),requests:state.requests.length}));
 await page.getByRole('button',{name:'Add sample schedule',exact:true}).click();
 await page.getByRole('button',{name:'Remove sample activities',exact:true}).waitFor();
 const sampleCount=await page.evaluate(()=>state.events.filter(e=>e.sample).length);
 if(sampleCount<3)throw Error('Expected several sample activities');
 const afterSamples=await page.evaluate(()=>({events:state.events.filter(e=>!e.sample).map(e=>e.id),requests:state.requests.length}));
 if(JSON.stringify(beforeSamples)!==JSON.stringify(afterSamples))throw Error('Adding samples changed real events or invitations');
 await page.locator('.sample-tag').first().waitFor();
 const minCalendarText=await page.locator('.calendar-event strong').first().evaluate(el=>parseFloat(getComputedStyle(el).fontSize));
 if(minCalendarText<14)throw Error('Calendar text is too small');
 await page.getByRole('button',{name:'Remove sample activities',exact:true}).click();
 await page.getByRole('button',{name:'Add sample schedule',exact:true}).waitFor();
 if(await page.evaluate(()=>state.events.some(e=>e.sample)))throw Error('Samples were not removed');
 await page.getByRole('button',{name:'Add sample schedule',exact:true}).click();
 await page.getByRole('button',{name:'Remove sample activities',exact:true}).waitFor();
 for(const width of [390,768,1440]){
  await page.setViewportSize({width,height:900});
  for(const name of ['Overview','Plan with AI','Calendar','Connections','Invitations']){
   await page.getByRole('button',{name,exact:true}).first().click();
   await page.getByRole('heading',{name,exact:true}).waitFor();
   if(await page.locator('nav .icon').count()!==5)throw Error('Navigation icons are missing');
   const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1);
   if(overflow)throw Error(`Horizontal page overflow: ${name}, width ${width}`);
  }
 }
 await page.setViewportSize({width:390,height:844});await page.getByRole('button',{name:'Overview',exact:true}).click();await page.getByRole('heading',{name:'Overview',exact:true}).waitFor();await page.screenshot({path:path.join(os.tmpdir(),'little-plans-mobile.png'),fullPage:true});
 await page.setViewportSize({width:1440,height:1050});await page.getByRole('button',{name:'Overview',exact:true}).click();await page.getByRole('heading',{name:'Overview',exact:true}).waitFor();await page.screenshot({path:path.join(os.tmpdir(),'little-plans-overview.png'),fullPage:true});
 await page.getByRole('button',{name:'Calendar',exact:true}).click();await page.getByRole('heading',{name:'Calendar',exact:true}).waitFor();await page.screenshot({path:path.join(os.tmpdir(),'little-plans-calendar.png'),fullPage:true});
 if(errors.length)throw Error(errors.join('\n'));
 console.log('PASS: sign-up, child profile, demo connection, saved approval after refresh, send, recipient acceptance, calendar import, conflict recovery, removable sample schedule, readable calendar text, consistent icons, all navigation at 390/768/1440px, no browser errors.');
 await browser.close();
})().catch(error=>{console.error(error);process.exit(1)});
