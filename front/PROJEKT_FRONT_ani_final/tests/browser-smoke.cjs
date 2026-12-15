// Изолированная проверка интерфейса с управляемыми HTTP-ответами.
// Реальный PostgreSQL/OIDC сценарий проверяется отдельно на общем стенде.
const assert = require('node:assert/strict');
const http = require('node:http');
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const root = path.resolve(__dirname, '..');
const dinoScreenshotDir = process.env.DINO_SCREENSHOT_DIR || '/tmp/gstu-dino-smoke';
const server = http.createServer(async (req, res) => {
  const file = path.resolve(root, '.' + decodeURIComponent(new URL(req.url, 'http://localhost').pathname));
  if (!file.startsWith(root + path.sep)) { res.writeHead(403).end(); return; }
  try { const body = await fs.readFile(file); res.setHeader('Content-Type', {'.html':'text/html','.js':'text/javascript','.css':'text/css','.png':'image/png','.gif':'image/gif','.jpg':'image/jpeg','.pdf':'application/pdf'}[path.extname(file)] || 'application/octet-stream'); res.end(body); }
  catch { res.writeHead(404).end(); }
});
(async () => {
  await fs.mkdir(dinoScreenshotDir,{recursive:true});
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const origin = `http://127.0.0.1:${server.address().port}`;
  const browser = await chromium.launch({headless:true});
  const page = await browser.newPage({viewport:{width:1280,height:900}});
  try {
    const errors = []; page.on('pageerror', error => errors.push(error.message));
    let bookingGate = null, meGate = null, failMe = false, networkBooking = false, blockOnPost = false;
    let failureStatus = 400;
    let user = null, expired = false, failBooking = false, bookingCalls = 0, calls = [], images = [], documents = [];
    let loan = {id:10,item_name:'Плата',serial_num:'UNO-001',quantity:1,start_time:'2026-11-20T09:00:00Z',due_time:'2026-11-21T09:00:00Z',status:'reserved',status_display:'Ожидает выдачи',user:{id:'user-id',email:'student@example.test',group_name:'ИТ-31'}};
    const intervalStart=new Date(new Date().getFullYear(),new Date().getMonth(),2,9);
    const intervalEnd=new Date(intervalStart.getFullYear(),intervalStart.getMonth(),3);
    const occupiedDay=`${intervalStart.getFullYear()}-${String(intervalStart.getMonth()+1).padStart(2,'0')}-02`;
    const freeBoundaryDay=occupiedDay.slice(0,-2)+'03';
    const equipment = [1,2].map(id => ({id,name:'Arduino Uno',serial_num:`UNO-00${id}`,category_name:'Платы',condition:'ok',condition_display:'Исправно',status:id===1?'issued':'available',status_display:id===1?'Выдано':'Свободно',reserved_intervals:[{start_time:intervalStart.toISOString(),due_time:intervalEnd.toISOString()}]}));
    const requests = [{id:3,user_id:'user-id',title:'Новый прибор',description:'Для лаборатории',request_type:'new',status:'pending'}];
    await page.route('**/api/**', async route => {
      const req = route.request(), url = new URL(req.url()), method = req.method(), endpoint = url.pathname;
      calls.push({endpoint,method,body:req.postData(),headers:req.headers()});
      const json = (data, status=200) => route.fulfill({status,contentType:'application/json',body:JSON.stringify(data)});
      if (method !== 'GET') assert.equal(req.headers()['x-csrftoken'], 'csrf-fixture');
      if (expired && ['/api/auth/me/', '/api/bookings/'].includes(endpoint)) return json({detail:'Срок подтверждения входа истёк.',login_url:'/accounts/login/?refresh=1'},401);
      if (endpoint === '/api/auth/csrf/') return json({csrf_token:'csrf-fixture'});
      if (endpoint === '/api/auth/me/') { if(meGate)await meGate;if(failMe)return route.abort('failed');return user ? json(user) : json({detail:'Требуется авторизация'},401); }
      if (endpoint === '/api/auth/logout/') {user=null; return json({logout_url:'/index.html'});}
      if (endpoint === '/api/categories/') return json([{id:1,name:'Платы'}]);
      if (endpoint === '/api/equipment/') return json(url.searchParams.get('search')==='пусто' ? [] : equipment);
      if (/^\/api\/equipment\/\d+\/$/.test(endpoint)) return json(equipment[0]);
      if (endpoint === '/api/batches/') return json([{id:5,name:'Методичка',total_quantity:10,available_quantity:5}]);
      if (endpoint === '/api/bookings/' && method==='POST') {
        bookingCalls++;
        if(bookingGate) await bookingGate;
        await new Promise(resolve => setTimeout(resolve,100));
        if(networkBooking)return route.abort('failed');
        if(blockOnPost){user.is_blocked=true;user.blocked_reason='Блокировка между проверкой и POST';}
        if(user?.is_blocked)return json({detail:'Действие недоступно'},403);
        if (!user) return json({detail:'Требуется авторизация'},401);
        if (failBooking) return json({detail:'Выбранный период занят'},failureStatus);
        return json({detail:'Бронь создана сервером',booking:{id:10}},201);
      }
      if (endpoint === '/api/bookings/my/') return json(loan.user.id === user?.id ? [loan] : []);
      if (endpoint === '/api/manage/loans/') return json([loan]);
      if (endpoint.endsWith('/cancel/')) {loan.status='cancelled';loan.status_display='Отменено';return json({status:'success'});}
      if (endpoint.endsWith('/issue/')) {loan.status='issued';loan.status_display='На руках';return json({status:'success'});}
      if (endpoint.endsWith('/return/')) {loan.status='returned';loan.status_display='Возвращено';return json({status:'success'});}
      if (endpoint === '/api/requests/') return method==='GET' ? json(user?.role === 'admin' ? requests : requests.filter(item => item.user_id === user?.id)) : json({detail:'Заявка зарегистрирована'},201);
      if (endpoint.endsWith('/resolve/')) {requests[0].status=JSON.parse(req.postData()).status;return json({status:'success'});}
      if (endpoint === '/api/manage/users/') return json([{id:'user-id',email:'student@example.test',role:'user',is_blocked:false}]);
      if (endpoint.endsWith('/block/')) return json({status:'success'});
      if (endpoint === '/api/manage/events/') return json([{id:1,action:'booking.issue',actor:{email:'admin@example.test'},loan_id:10,item_name:'Arduino Uno',serial_num:'UNO-001',group_name:'ИТ-31',previous_status:'reserved',new_status:'issued',created_at:'2026-11-20T09:00:00Z',details:{note:'<script>alert(1)</script>'}}]);
      if (endpoint === '/api/manage/equipment/' && method === 'POST') return json({status:'success',equipment:{id:99,...JSON.parse(req.postData())}},201);
      if (/^\/api\/manage\/equipment\/\d+\/$/.test(endpoint) && ['PATCH','PUT'].includes(method)) return json({status:'success',equipment:{id:1,...JSON.parse(req.postData())}},200);
      if (/^\/api\/manage\/equipment\/\d+\/$/.test(endpoint) && method === 'DELETE') return json({status:'success',equipment_id:1},200);
      if (endpoint === '/api/manage/stats/') return json({counters:{total_bookings:3,active_bookings:1,overdue_bookings:0,total_equipment:2},top_equipment:[{equipment_id:1,name:'Arduino Uno',count:2}],groups:[{group_name:'ИТ-31',total_bookings:3}]});
      if (endpoint === '/api/manage/users/sync-jobs/') return json([{id:1,user:{email:'student@example.test'},state:'completed',attempts:1}]);
      if (endpoint === '/api/manage/users/import/') return json({detail:'Импорт выполнен',created:1});
      if (endpoint.endsWith('/images/')) {
        if (method==='GET') return json(images);
        images.push({id:7,image_url:'/image/logo.png',is_main:true});return json(images[0],201);
      }
      if (endpoint.endsWith('/documents/')) {
        if (method==='GET') return json(documents);
        documents.push({id:8,title:'Инструкция',file_url:'/instruction.pdf'});return json(documents[0],201);
      }
      if (method==='DELETE' && endpoint.includes('/images/')) {images=[];return route.fulfill({status:204});}
      if (method==='DELETE' && endpoint.includes('/documents/')) {documents=[];return route.fulfill({status:204});}
      throw new Error(`Неожиданный API ${method} ${endpoint}`);
    });
    await page.route('**/accounts/login/**', async route => {
      const url = new URL(route.request().url());
      assert.equal(url.searchParams.get('refresh'),'1');
      const next = url.searchParams.get('next');
      assert.ok(next.startsWith('/') && !next.startsWith('//'));
      expired = false;
      await route.fulfill({status:302,headers:{location:next}});
    });
    await page.goto(origin+'/index.html');
    assert.equal(await page.locator('#session-avatar svg').count(),1);
    assert.equal(await page.locator('.banner img').getAttribute('src'),'image/banner.jpg');
    assert.equal(await page.locator('.banner img').evaluate(image=>image.complete&&image.naturalWidth>0),true);
    assert.equal(await page.locator('#catalog-filter button').evaluate(button=>getComputedStyle(button).backgroundColor),'rgb(26, 115, 232)');
    const rulesResponse=await page.request.get(origin+'/terms_of_use.pdf');
    assert.equal(rulesResponse.status(),200);
    assert.match(rulesResponse.headers()['content-type'],/application\/pdf/);
    assert.equal((await rulesResponse.body()).subarray(0,5).toString('ascii'),'%PDF-');
    await page.getByText('Найдено: 2',{exact:true}).waitFor();
    assert.equal(await page.locator('#cards-container .state-issued').count(),1);
    assert.equal(await page.locator('#cards-container .state-available').count(),1);
    assert.notEqual(await page.locator('#cards-container .state-issued').evaluate(node=>getComputedStyle(node).color),await page.locator('#cards-container .state-available').evaluate(node=>getComputedStyle(node).color));
    const chooseLanguage=async lang=>{await page.locator('#currentLangBtn').click();await page.locator(`[data-lang="${lang}"]`).click();};
    for(const [lang,button] of [['en','Book'],['be','Забраніраваць'],['fr','Réserver'],['ru','Забронировать']]){
      await chooseLanguage(lang);await page.locator('#cards-container').getByRole('button',{name:button,exact:true}).first().waitFor();
      assert.equal(await page.locator('html').getAttribute('lang'),lang);
      assert.match(await page.locator('#cards-container').innerText(),/Arduino Uno/);
      await page.reload();await page.locator('#cards-container').getByRole('button',{name:button,exact:true}).first().waitFor();
    }
    await page.locator('#themeToggle').click();assert.equal(await page.locator('#themeToggle').getAttribute('aria-pressed'),'true');
    await page.reload();await page.locator('#cards-container .card').first().waitFor();assert.equal(await page.locator('body').evaluate(el=>el.classList.contains('dark-theme')),true);
    assert.equal(await page.locator('#cards-container .book-btn').first().evaluate(button=>getComputedStyle(button).backgroundColor),'rgb(26, 115, 232)');
    await page.screenshot({path:'/tmp/gstu-ui-restored-dark.png',fullPage:true,animations:'disabled'});await page.locator('#themeToggle').click();
    await page.screenshot({path:'/tmp/gstu-ui-restored-catalog.png',fullPage:true,animations:'disabled'});
    assert.equal(await page.locator('#cards-container .card').count(),2);
    assert.match(await page.locator('#cards-container').innerText(),/UNO-001/);
    assert.match(await page.locator('#cards-container').innerText(),/UNO-002/);
    assert.equal(await page.locator('#admin-link').isVisible(),false);
    assert.equal(await page.locator('#profile-link').isVisible(),false);
    await page.locator('#cards-container button').first().click();
    await page.screenshot({path:'/tmp/gstu-ui-restored-detail.png',fullPage:false,animations:'disabled'});
    await page.locator('#book-button').click();
    await page.locator('#booking-form').waitFor();
    assert.equal(await page.locator('#cancel-booking').evaluate(button=>getComputedStyle(button).backgroundColor),'rgb(220, 38, 38)');
    assert.equal(await page.locator('[name=quantity]').count(),0);
    const rulesLink=page.locator('#agree-rules').locator('xpath=..').getByRole('link');
    assert.equal(await rulesLink.getAttribute('href'),'/terms_of_use.pdf');
    const linkedRulesResponse=await page.request.get(new URL(await rulesLink.getAttribute('href'),page.url()).href);
    assert.equal(linkedRulesResponse.status(),200);
    assert.equal((await linkedRulesResponse.body()).subarray(0,5).toString('ascii'),'%PDF-');
    assert.equal(await rulesLink.getAttribute('target'),'_blank');
    assert.equal(await rulesLink.getAttribute('rel'),'noopener noreferrer');
    await page.evaluate(async()=>{const {selectLanguage}=await import('/js/i18n.js');selectLanguage('en');});
    assert.equal(await page.locator('#agree-rules').locator('xpath=..').getByRole('link').innerText(),'terms of use');
    await page.evaluate(async()=>{const {selectLanguage}=await import('/js/i18n.js');selectLanguage('ru');});
    assert.equal(await page.locator(`[data-date="${occupiedDay}"].reserved-day`).count(),1);
    assert.equal(await page.locator(`[data-date="${freeBoundaryDay}"].reserved-day`).count(),0);
    const today = new Date(); today.setMinutes(today.getMinutes()-today.getTimezoneOffset()); const day=today.toISOString().slice(0,10);
    await page.locator(`[data-date="${day}"]`).click();await page.locator(`[data-date="${day}"]`).click();
    assert.equal(await page.locator('[name=start_time]').inputValue(),day);assert.equal(await page.locator('[name=due_time]').inputValue(),day);
    assert.equal(await page.locator('#confirm-booking').isDisabled(),true);
    await page.locator('#agree-rules').check();
    await page.screenshot({path:'/tmp/gstu-ui-restored-booking.png',fullPage:false,animations:'disabled'});
    assert.equal(await page.locator('#confirm-booking').isDisabled(),true);
    await page.getByRole('link',{name:'Войти через Keycloak'}).waitFor();
    assert.match(await page.getByRole('link',{name:'Войти через Keycloak'}).getAttribute('href'),/^\/accounts\/login\/\?refresh=1&next=/);
    await page.locator('#close-booking').click();
    user={id:'user-id',email:'student@example.test',role:'user',group_name:'ИТ-31'};
    expired = true;
    const returnTo = '/profile.html?status=reserved&next=https%3A%2F%2Fother.example';
    await page.goto(origin+returnTo);
    await page.getByText('Срок подтверждения входа истёк.',{exact:false}).waitFor();
    const login = await page.getByRole('link',{name:'Войти через Keycloak'}).getAttribute('href');
    assert.equal(await page.locator('#login-link').getAttribute('href'),login);
    assert.equal(new URL(login,origin).pathname,'/accounts/login/');
    assert.equal(new URL(login,origin).searchParams.get('refresh'),'1');
    assert.equal(new URL(login,origin).searchParams.get('next'),returnTo);
    await page.locator('#login-link').click();
    await page.locator('#profile-card').getByText('student@example.test',{exact:true}).first().waitFor();
    assert.equal(page.url(),origin+returnTo);
    assert.equal(await page.locator('#login-link').isVisible(),false);
    assert.equal(await page.locator('#profile-link').isVisible(),true);
    await page.goto(origin+'/index.html'); await page.locator('#cards-container button').first().click(); await page.locator('#book-button').click();
    await page.locator(`[data-date="${day}"]`).click();await page.locator(`[data-date="${day}"]`).click();await page.locator('#agree-rules').check();
    expired=true;
    await page.locator('#confirm-booking').click();
    await page.getByRole('link',{name:'Войти через Keycloak'}).waitFor();
    assert.equal(await page.locator('#login-link').isVisible(),true);
    assert.equal(await page.locator('#logout').isVisible(),false);
    assert.equal(new URL(await page.locator('#login-link').getAttribute('href'),origin).searchParams.get('refresh'),'1');
    expired=false;
    failBooking=true; await page.locator('#confirm-booking').click(); await page.getByText('Выбранный период занят',{exact:true}).waitFor();
    assert.equal(await page.getByText('Бронь создана сервером',{exact:true}).count(),0);
    assert.equal(await page.locator('#dino-layer').count(),0);
    assert.equal(await page.locator('[name=start_time]').inputValue(),day);
    assert.equal(await page.locator('#agree-rules').isChecked(),true);
    // Смена языка меняет подписи, но не поля формы и правдивый текст отказа API.
    await page.evaluate(async()=>{const {selectLanguage}=await import('/js/i18n.js');selectLanguage('en');});
    assert.equal(await page.locator('#confirm-booking').innerText(),'Confirm booking');
    assert.equal(await page.locator('[name=start_time]').inputValue(),day);
    assert.equal(await page.locator('#agree-rules').isChecked(),true);
    await page.getByText('Выбранный период занят',{exact:true}).waitFor();
    await page.evaluate(async()=>{const {selectLanguage}=await import('/js/i18n.js');selectLanguage('ru');});
    failBooking=false; const before=bookingCalls;
    let releaseResponse;
    bookingGate=new Promise(resolve=>{releaseResponse=resolve;});
    await Promise.all([
      page.waitForRequest(req=>new URL(req.url()).pathname==='/api/bookings/'&&req.method()==='POST'),
      page.locator('#booking-form').evaluate(form=>{form.requestSubmit();form.requestSubmit();})
    ]);
    assert.equal(await page.locator('#dino-layer').count(),0);
    assert.equal(await page.locator('.booking-result').count(),0);
    assert.equal(await page.locator('#confirm-booking').isDisabled(),true);
    releaseResponse();bookingGate=null;
    await page.getByText('Бронь создана сервером',{exact:true}).waitFor(); assert.equal(bookingCalls,before+1);
    assert.equal(await page.locator('#booking-modal').getAttribute('data-booking-animation'),'success');
    assert.equal(await page.locator('#confirm-booking').count(),0);
    const phase = name => page.waitForFunction(name => document.querySelector('#booking-modal')?.dataset.dinoPhase === name, name);
    const scene = () => page.evaluate(() => {
      const box = selector => {const r=document.querySelector(selector).getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height,right:r.right,bottom:r.bottom};};
      return {modal:box('#booking-modal'),dino:box('#dino-container'),layer:box('#dino-layer'),viewport:innerWidth};
    });
    await phase('approach');
    const initial = await scene();
    assert.equal(initial.layer.x,0);assert.equal(initial.layer.y,0);
    assert.equal(initial.layer.width,initial.viewport);
    assert.equal(await page.locator('#dino-layer').evaluate(el=>el.parentElement.id),'booking-modal');
    assert.equal(await page.locator('[popover]').count(),0);
    await phase('carry');
    const carried = await (await page.waitForFunction(x => {
      const modal=document.querySelector('#booking-modal'),dino=document.querySelector('#dino-container'),layer=document.querySelector('#dino-layer');
      if(!dino)return false;
      const m=modal.getBoundingClientRect(),d=dino.getBoundingClientRect(),l=layer.getBoundingClientRect();
      return modal.dataset.dinoPhase==='carry' && m.x>x+100 && d.right>0 && d.x<innerWidth
        ? {modal:m.toJSON(),dino:d.toJSON(),layer:l.toJSON(),viewport:innerWidth} : false;
    }, initial.modal.x)).jsonValue();
    assert.ok(carried.modal.x > initial.modal.x+100, 'Двигается вся поверхность native dialog');
    assert.ok(carried.dino.right > 0 && carried.dino.x < carried.viewport, 'Бегущий Dino виден');
    assert.equal(carried.layer.x,0, 'Сцена не уезжает второй раз вместе с окном');
    await page.screenshot({path:path.join(dinoScreenshotDir,'ui-carry.png')});
    await phase('return');
    await page.waitForFunction(() => document.querySelector('#booking-modal').getBoundingClientRect().x < innerWidth - 100);
    await page.screenshot({path:path.join(dinoScreenshotDir,'ui-return.png')});
    assert.equal(await page.locator('#final-dino-container').count(),0);
    // Дожидаемся настоящего завершения, не ускоряя CSS/WAAPI скриншотом.
    await page.waitForFunction(()=>!document.querySelector('#booking-modal').dataset.bookingAnimation);
    assert.equal(await page.locator('#dino-layer').count(),0);
    const returned=await page.locator('#booking-modal').boundingBox();assert.ok(Math.abs(returned.x-initial.modal.x)<1);
    assert.equal(await page.locator('#booking-modal').evaluate(el=>el.getAnimations().length),0);
    await page.getByText('Бронь создана сервером',{exact:true}).waitFor();
    await page.locator('#close-booking').click();
    await page.locator('#booking-modal').waitFor({state:'hidden'});
    await page.waitForFunction(()=>document.activeElement?.matches('#cards-container button'));
    const reopenAndBook = async () => {
      await page.locator('#cards-container button').first().click();
      await page.locator('#book-button').click();
      await page.locator(`[data-date="${day}"]`).click();await page.locator(`[data-date="${day}"]`).click();
      await page.locator('#agree-rules').check();
      const previous=bookingCalls;
      await page.locator('#confirm-booking').click();
      await page.getByText('Бронь создана сервером',{exact:true}).waitFor();
      assert.equal(bookingCalls,previous+1);
    };
    const noScene = async () => {
      assert.equal(await page.locator('#dino-layer').count(),0);
      assert.equal(await page.locator('#booking-modal').getAttribute('data-dino-phase'),null);
      await page.waitForFunction(()=>document.querySelector('#booking-modal').getAnimations().length===0);
      assert.equal(await page.locator('body').evaluate(el=>el.classList.contains('locked')),false);
    };
    // ESC в середине уноса, повторное открытие и кнопка закрытия во время подбегания.
    await reopenAndBook();await phase('carry');await page.keyboard.press('Escape');
    await page.locator('#booking-modal').waitFor({state:'hidden'});await noScene();
    await reopenAndBook();await phase('approach');await page.locator('#close-booking').click();
    await page.locator('#booking-modal').waitFor({state:'hidden'});await noScene();
    // Tab останавливает декорацию до перехода фокуса на ссылку в окне.
    await reopenAndBook();await phase('carry');await page.keyboard.press('Tab');await noScene();
    assert.equal(await page.locator('#booking-modal').evaluate(el=>el.contains(document.activeElement)),true);
    await page.keyboard.press('Shift+Tab');assert.equal(await page.locator('#close-booking').evaluate(el=>el===document.activeElement),true);
    // Настройка reduced-motion меняется и во время уже запущенной сцены.
    await page.locator('#close-booking').click();await reopenAndBook();await phase('approach');
    await page.emulateMedia({reducedMotion:'reduce'});await page.waitForFunction(()=>!document.querySelector('#dino-layer'));await noScene();
    await page.getByText('Бронь создана сервером',{exact:true}).waitFor();
    await page.mouse.click(4,4);await page.locator('#booking-modal').waitFor({state:'hidden'});
    await page.emulateMedia({reducedMotion:'no-preference'});
    // На узком экране сцена тоже закреплена в viewport, диалог возвращается целиком.
    await page.setViewportSize({width:390,height:844});await reopenAndBook();await phase('carry');
    await page.waitForFunction(()=>document.querySelector('#booking-modal').getBoundingClientRect().x>96);
    const mobileScene=await scene();assert.equal(mobileScene.layer.x,0);assert.equal(mobileScene.layer.width,390);
    assert.ok(mobileScene.dino.right>0 && mobileScene.dino.x<390);
    assert.ok(mobileScene.modal.width<=390);assert.ok(mobileScene.modal.x>96);
    await page.screenshot({path:path.join(dinoScreenshotDir,'ui-mobile-carry.png')});
    await page.waitForFunction(()=>!document.querySelector('#dino-layer'));
    assert.equal(await page.locator('#final-dino-container').count(),0);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    await page.keyboard.press('Escape');await page.locator('#booking-modal').waitFor({state:'hidden'});await noScene();
    await page.setViewportSize({width:1280,height:900});
    // Закрытая форма не оживает от запоздавшего успешного ответа API.
    await page.locator('#cards-container button').first().click();await page.locator('#book-button').click();
    await page.locator(`[data-date="${day}"]`).click();await page.locator(`[data-date="${day}"]`).click();await page.locator('#agree-rules').check();
    bookingGate=new Promise(resolve=>{releaseResponse=resolve;});
    await Promise.all([page.waitForRequest(req=>new URL(req.url()).pathname==='/api/bookings/'&&req.method()==='POST'),page.locator('#confirm-booking').click()]);
    await page.locator('#close-booking').click();
    const response=page.waitForResponse(res=>new URL(res.url()).pathname==='/api/bookings/'&&res.request().method()==='POST');
    releaseResponse();bookingGate=null;await response;
    await page.waitForFunction(()=>document.querySelector('#booking-modal .booking-result'));
    await page.waitForFunction(()=>document.activeElement?.matches('#cards-container button'));
    await page.locator('#booking-modal').waitFor({state:'hidden'});await noScene();
    // Оба native dialog закрываются по фону и не оставляют инертный каталог.
    await page.locator('#cards-container button').first().click();await page.mouse.click(4,4);
    await page.locator('#detail-dialog').waitFor({state:'hidden'});
    await page.emulateMedia({reducedMotion:'reduce'}); await page.getByRole('button',{name:'Методические материалы',exact:true}).click();
    await page.getByText('Доступно 5 из 10',{exact:true}).waitFor(); await page.locator('#cards-container button').click(); await page.locator('#book-button').click();
    await page.locator('[name=quantity]').fill('2');await page.locator(`[data-date="${day}"]`).click();await page.locator(`[data-date="${day}"]`).click();await page.locator('#agree-rules').check();await page.locator('#confirm-booking').click();await page.getByText('Бронь создана сервером',{exact:true}).waitFor();
    assert.equal(await page.locator('#dino-layer').count(),0);await page.emulateMedia({reducedMotion:'no-preference'});
    assert.equal(JSON.parse(calls.filter(c=>c.endpoint==='/api/bookings/'&&c.method==='POST').at(-1).body).quantity,2);
    await page.goto(origin+'/profile.html');await page.getByRole('button',{name:'Отменить бронь',exact:true}).click();await page.locator('#bookings-list').getByText('Отменено',{exact:true}).waitFor();
    await page.goto(origin+'/admin.html');await page.getByText('Этот раздел доступен только администратору кафедры.',{exact:true}).waitFor();assert.equal(await page.locator('#admin-content').isVisible(),false);
    user=null;
    await page.goto(origin+'/admin.html');await page.waitForURL('**/index.html');await page.locator('#cards-container .card').first().waitFor();
    await page.goto(origin+'/profile.html');
    await page.getByRole('link',{name:'Войти через Keycloak'}).waitFor();
    assert.equal(await page.locator('#session-message').isVisible(),true);
    assert.equal(await page.locator('.page-title').isVisible(),false);
    assert.equal(await page.locator('.content-wrapper').isVisible(),false);
    const guestFooter=await page.locator('.footer').boundingBox();
    assert.ok(Math.abs(guestFooter.y+guestFooter.height-900)<1);
    assert.ok(guestFooter.width<1280);
    user={id:'admin-id',email:'admin@example.test',role:'admin'};loan.status='reserved';loan.status_display='Ожидает выдачи';
    requests.push({id:4,user_id:'admin-id',title:'Заявка администратора',description:'Собственная заявка',request_type:'new',status:'pending'});
    await page.goto(origin+'/profile.html');
    await page.locator('#requests-list').getByText('№ 4 · Заявка администратора',{exact:true}).waitFor();
    assert.equal(await page.locator('#requests-list .card').count(),1);
    assert.equal(await page.locator('#requests-list').getByText('№ 3 · Новый прибор',{exact:true}).count(),0);
    await page.getByText('Бронирований пока нет. Выберите предмет в каталоге.',{exact:true}).waitFor();
    assert.equal(await page.locator('#bookings-list .card').count(),0);
    await chooseLanguage('fr');await page.getByRole('heading',{name:'Mes demandes',exact:true}).waitFor();
    await page.locator('#requests-list').getByText('№ 4 · Заявка администратора',{exact:true}).waitFor();
    await page.screenshot({path:'/tmp/gstu-ui-restored-profile-fr.png',fullPage:true,animations:'disabled'});await chooseLanguage('ru');
    requests.pop();
    await page.reload();
    await page.locator('#requests-list').getByText('Заявок пока нет.',{exact:true}).waitFor();
    delete requests[0].user_id;
    await page.reload();
    await page.getByText('Не удалось определить владельцев заявок. Обновите страницу позже.',{exact:true}).waitFor();
    assert.equal(await page.locator('#requests-list .card').count(),0);
    requests[0].user_id='user-id';
    await page.goto(origin+'/admin.html');await page.locator('#admin-results .state-reserved').waitFor();await page.getByRole('button',{name:'Выдать',exact:true}).waitFor();assert.equal(await page.locator('#admin-results .card > .actions + button').evaluate(button=>getComputedStyle(button).marginTop),'12px');await page.getByRole('button',{name:'Выдать',exact:true}).click();await page.locator('#admin-results .state-issued').waitFor();await page.getByRole('button',{name:'Принять возврат',exact:true}).click();await page.locator('#admin-results').getByText('Возвращено',{exact:true}).waitFor();
    await page.getByRole('button',{name:'Пользователи',exact:true}).click();await page.locator('[name=blocked_reason]').fill('Просрочка');await Promise.all([page.waitForResponse(r=>new URL(r.url()).pathname === '/api/manage/users/'), page.getByRole('button',{name:'Заблокировать',exact:true}).click()]);
    await page.getByRole('button',{name:'Заявки',exact:true}).click();await page.locator('#admin-results .state-pending').waitFor();await page.locator('#admin-results').getByText('№ 3 · Новый прибор',{exact:true}).waitFor();await page.locator('#admin-results [name=status]').selectOption('approved');await page.getByRole('button',{name:'Сохранить',exact:true}).click();await page.locator('#admin-results .state-approved').waitFor();await page.getByText('Закупка · Одобрено',{exact:true}).waitFor();
    await chooseLanguage('en');await page.getByRole('button',{name:'Save',exact:true}).waitFor();
    await page.locator('#admin-results').getByText('№ 3 · Новый прибор',{exact:true}).waitFor();
    await page.screenshot({path:'/tmp/gstu-ui-restored-admin-en.png',fullPage:true,animations:'disabled'});await chooseLanguage('ru');
    await page.getByRole('button',{name:'Оборудование',exact:true}).click();await page.getByRole('button',{name:'Добавить оборудование',exact:true}).waitFor();
    await page.getByRole('button',{name:'Журнал событий',exact:true}).click();await page.getByText('booking.issue',{exact:true}).waitFor();await page.getByText('Arduino Uno (UNO-001)',{exact:true}).waitFor();await page.getByText('ИТ-31',{exact:true}).waitFor();assert.equal(await page.locator('#admin-results script').count(),0);
    await page.getByRole('button',{name:'Статистика',exact:true}).click();await page.getByText('Arduino Uno · 2 броней',{exact:true}).waitFor();
    await page.getByRole('button',{name:'Импорт пользователей',exact:true}).click();await page.getByText('completed',{exact:true}).waitFor();assert.equal(await page.locator('#admin-results .widget-card > label + button').evaluate(button=>getComputedStyle(button).marginTop),'12px');await page.locator('[name=csv_file]').setInputFiles({name:'users.csv',mimeType:'text/csv',buffer:Buffer.from('email,first_name,last_name,role\nstudent@example.test,Иван,Иванов,user')});await page.getByRole('button',{name:'Импортировать',exact:true}).click();await page.getByText('Импорт выполнен',{exact:true}).waitFor();
    await page.goto(origin+'/index.html');await page.locator('#cards-container button').first().click();await page.locator('input[accept="image/jpeg,image/png,image/webp"]').setInputFiles({name:'photo.png',mimeType:'image/png',buffer:Buffer.from('fixture')});await page.getByRole('button',{name:'Загрузить фото',exact:true}).click();await page.getByText('Основное фото',{exact:true}).waitFor();
    page.on('dialog',d=>d.accept());await page.getByRole('button',{name:'Удалить фото',exact:true}).click();await page.getByText('Фотографий пока нет.',{exact:true}).waitFor();
    await page.locator('input[accept="application/pdf"]').setInputFiles({name:'doc.pdf',mimeType:'application/pdf',buffer:Buffer.from('fixture')});await page.getByRole('button',{name:'Загрузить PDF',exact:true}).click();await page.getByRole('link',{name:'Инструкция',exact:true}).waitFor();await page.getByRole('button',{name:'Удалить PDF',exact:true}).click();await page.getByText('Документов пока нет.',{exact:true}).waitFor();
    await page.locator('.dialog-close').click();await page.setViewportSize({width:390,height:844});await page.screenshot({path:process.env.SCREENSHOT_PATH || '/tmp/gstu-ui-mobile.png',fullPage:true,animations:'disabled'});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth),true);
    for(const lang of ['en','be','fr','ru']){await chooseLanguage(lang);assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);if(lang==='fr')await page.screenshot({path:'/tmp/gstu-ui-restored-mobile-fr.png',fullPage:true,animations:'disabled'});}
    await page.locator('#cards-container button').first().click();await page.locator('#book-button').click();
    await page.screenshot({path:'/tmp/gstu-ui-restored-booking-mobile.png',fullPage:false,animations:'disabled'});
    assert.equal(await page.locator('#booking-modal').evaluate(el=>el.scrollWidth<=el.clientWidth),true);
    await page.locator('#close-booking').click();
    const openAttempt = async (double=false) => {
      await page.locator('#cards-container button').first().click();
      await page.locator('#book-button').waitFor();
      if(double) await page.locator('#book-button').evaluate(button=>{button.click();button.click();});
      else await page.locator('#book-button').click();
    };
    const closeAttempt = async () => {
      await page.locator('#close-booking').click();await page.locator('#booking-modal').waitFor({state:'hidden'});await noScene();
    };
    const fillAttempt = async () => {
      await page.locator(`[data-date="${day}"]`).click();await page.locator(`[data-date="${day}"]`).click();await page.locator('#agree-rules').check();
    };
    const blockedReason='<img src=x onerror=alert(1)> Причина API & <script>test</script>';
    user.is_blocked=true;user.blocked_reason=blockedReason;
    await page.reload();await page.locator('#cards-container button').first().waitFor();
    assert.equal(await page.locator('#final-dino-container').count(),0, 'Загрузка страницы не запускает Dino');
    const blockedPosts=bookingCalls;
    const meBefore=calls.filter(c=>c.endpoint==='/api/auth/me/').length;
    await page.evaluate(()=>{
      window.blockedPhases=[];
      window.blockedObserver=new MutationObserver(()=>{
        const modal=document.querySelector('#booking-modal');const phase=modal.dataset.dinoPhase;
        if(phase && window.blockedPhases.at(-1)?.phase!==phase)window.blockedPhases.push({phase,time:performance.now(),src:modal.querySelector('#final-dino-container img')?.src});
        if(modal.querySelector('.reason-box') && !window.reasonTime)window.reasonTime=performance.now();
      });
      window.blockedObserver.observe(document.querySelector('#booking-modal'),{subtree:true,childList:true,attributes:true});
    });
    await openAttempt(true);await phase('blocked-enter');
    assert.equal(calls.filter(c=>c.endpoint==='/api/auth/me/').length,meBefore+1);
    assert.equal(await page.locator('.reason-box').count(),0);
    assert.equal(await page.getByText(blockedReason,{exact:true}).count(),0);
    assert.match(await page.locator('#final-dino-container img').getAttribute('src'),/\.png$/);
    await page.waitForFunction(()=>document.querySelector('#final-dino-container').getBoundingClientRect().y<innerHeight-100);
    const blockedBox=await page.locator('#final-dino-container').boundingBox();
    assert.ok(blockedBox.x>=0 && blockedBox.x+blockedBox.width<=390);
    await page.screenshot({path:path.join(dinoScreenshotDir,'ui-blocked-mobile-enter.png')});
    await page.getByText(blockedReason,{exact:true}).waitFor();
    const phases=await page.evaluate(()=>({phases:window.blockedPhases,time:window.reasonTime}));
    assert.equal(phases.phases.filter(p=>p.phase==='blocked-press').length,1);
    assert.match(phases.phases.find(p=>p.phase==='blocked-press').src,/^blob:/);
    assert.ok(phases.time-phases.phases.find(p=>p.phase==='blocked-press').time>=280, 'Причина после полного GIF (300 ms, допустим один кадр измерения)');
    assert.equal(await page.locator('.reason-box img, .reason-box script').count(),0);
    assert.equal(bookingCalls,blockedPosts);assert.equal(await page.locator('.booking-result').count(),0);await noScene();
    await page.screenshot({path:path.join(dinoScreenshotDir,'ui-blocked-mobile-reason.png')});
    await page.evaluate(()=>window.blockedObserver.disconnect());await closeAttempt();
    // Блокировка после загрузки страницы: const user каталога уже устарел.
    user.is_blocked=false;await page.reload();await page.locator('#cards-container button').first().waitFor();
    user.is_blocked=true;user.blocked_reason='Свежая блокировка после загрузки';
    await openAttempt();await phase('blocked-enter');await page.keyboard.press('Escape');
    await page.locator('#booking-modal').waitFor({state:'hidden'});await noScene();
    await openAttempt();await phase('blocked-enter');await closeAttempt();
    await openAttempt();await phase('blocked-enter');await page.mouse.click(4,4);
    await page.locator('#booking-modal').waitFor({state:'hidden'});await noScene();
    await openAttempt();await phase('blocked-enter');await page.keyboard.press('Tab');
    await page.getByText(user.blocked_reason,{exact:true}).waitFor();await noScene();await closeAttempt();
    await page.emulateMedia({reducedMotion:'reduce'});await openAttempt();
    await page.getByText(user.blocked_reason,{exact:true}).waitFor();await noScene();await closeAttempt();
    await page.emulateMedia({reducedMotion:'no-preference'});
    assert.equal(bookingCalls,blockedPosts);
    // Ответ проверки после закрытия не запускает сцену в следующем окне.
    let releaseMe;meGate=new Promise(resolve=>{releaseMe=resolve;});
    const meRequest=page.waitForRequest(req=>new URL(req.url()).pathname==='/api/auth/me/');
    await openAttempt();await meRequest;await closeAttempt();
    const meResponse=page.waitForResponse(res=>new URL(res.url()).pathname==='/api/auth/me/');
    releaseMe();meGate=null;await meResponse;
    await page.locator('#booking-modal').waitFor({state:'hidden'});await noScene();
    user.is_blocked=false;await openAttempt();await fillAttempt();
    // Запрет, появившийся после предварительной проверки, подтверждается повторным me.
    blockOnPost=true;const beforeBlockedPost=bookingCalls;
    await page.locator('#booking-form').evaluate(form=>{form.requestSubmit();form.requestSubmit();});
    await phase('blocked-enter');assert.equal(bookingCalls,beforeBlockedPost+1);
    assert.equal(await page.locator('.reason-box').count(),0);
    await page.getByText('Блокировка между проверкой и POST',{exact:true}).waitFor();
    assert.equal(await page.locator('.booking-result').count(),0);await noScene();await closeAttempt();
    blockOnPost=false;user.is_blocked=false;
    // 403, сетевая ошибка и отказ проверки не доказывают блокировку.
    failBooking=true;failureStatus=403;await openAttempt();await fillAttempt();
    await page.locator('#confirm-booking').click();await page.getByText('Выбранный период занят',{exact:true}).waitFor();await noScene();await closeAttempt();
    failBooking=false;failureStatus=400;networkBooking=true;await openAttempt();await fillAttempt();
    await page.locator('#confirm-booking').click();await page.locator('.form-message.error').waitFor();await noScene();await closeAttempt();networkBooking=false;
    failMe=true;const postsBeforeCheckFailure=bookingCalls;await openAttempt();
    await page.locator('.form-message.error').waitFor();assert.equal(await page.locator('#confirm-booking').isDisabled(),true);
    await noScene();await closeAttempt();assert.equal(bookingCalls,postsBeforeCheckFailure);failMe=false;
    equipment[0].technical_status='repair';await page.locator('#cards-container button').first().click();
    await page.locator('#book-button').waitFor();
    assert.equal(await page.locator('#book-button').isDisabled(),true);
    assert.equal(await page.locator('#book-button').innerText(),'Недоступно для бронирования');
    await page.locator('.dialog-close').click();await page.locator('#detail-dialog').waitFor({state:'hidden'});delete equipment[0].technical_status;
    await page.locator('#logout').click();await page.locator('#login-link').waitFor({state:'visible'});
    assert.deepEqual(errors,[]);
    console.log('PASS: каталог, отдельные приборы, 401, ошибки брони, партии, профиль/отмена, роли, выдача/возврат, блокировка, заявки, журнал, статистика, CSV, фото/PDF/204, мобильная вёрстка, logout, RU/EN/BE/FR, тема, календарь, бегущий Dino только при успехе, кнопка только при актуальной блокировке, однократный GIF перед причиной, 400/403/401/сеть без ложного бана, фазы/координаты всего окна и Dino, естественное завершение, ESC/кнопка/фон/Tab, повторное открытие, поздний ответ, reduced-motion, мобильная сцена и защита от двойного submit.');
  } catch (error) { console.error(await page.locator('body').innerText()); throw error; } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;}).finally(()=>server.close());
