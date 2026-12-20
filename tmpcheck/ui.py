import sys, os
from playwright.sync_api import sync_playwright
name, base, out = sys.argv[1:4]; os.makedirs(out, exist_ok=True); bad=[]
def ok(n,c,i=''):
    print('ok  ' if c else 'BAD ', name, n, '' if c else i, flush=True); c or bad.append(n)
PAGES=('','play','puzzles','trainers','vision','learn','openings','traps','endgames','games','analysis','progress','settings','traps/quiz')
with sync_playwright() as p:
    b=getattr(p,name).launch(); errs=[]
    def new(w,h,**k):
        pg=b.new_context(viewport={'width':w,'height':h},**k).new_page()
        pg.on('pageerror',lambda x:errs.append('page: '+str(x))); pg.on('console',lambda m:errs.append(m.type+': '+m.text) if m.type in('error','warning') else None); return pg
    def go(pg,r): pg.goto('about:blank'); pg.goto(base+'/#/'+r); pg.wait_for_selector('.page.enter',timeout=30000); pg.wait_for_timeout(900)
    desk=new(1440,900); phone=new(390,844,device_scale_factor=2,has_touch=True)
    for r in PAGES:
        for q,s in ((desk,'desk'),(phone,'phone')):
            before=len(errs); go(q,r); over=q.evaluate('document.documentElement.scrollWidth-innerWidth')
            ok(f'{s} /{r}', over<=0 and len(errs)==before and q.locator('.notice.bad').count()==0, (over,errs[before:]))
            q.screenshot(path=f"{out}/{name}-{s}-{r.replace('/','_') or 'today'}.png")
    # a game against a bot: castle by dragging, then a move by two clicks
    go(desk,'play?color=white&elo=400&fen=r3k2r/pppp1ppp/2n5/4p3/4P3/2N5/PPPP1PPP/R3K2R%20w%20KQkq%20-%200%201'); desk.get_by_role('button',name='Start game').click(); desk.wait_for_timeout(700)
    box=desk.locator('.stage cg-board').bounding_box(); w=box['width']/8; at=lambda f,r:(box['x']+(f+.5)*w,box['y']+(7-r+.5)*w)
    desk.mouse.move(*at(4,0)); desk.mouse.down(); desk.mouse.move(*at(5,1),steps=4); desk.mouse.move(*at(6,0),steps=4); desk.mouse.up(); desk.wait_for_timeout(600)
    ok('drag', 'O-O' in desk.locator('.moves').inner_text(), desk.locator('.moves').inner_text())
    for _ in range(40):
        t=desk.locator('.moves').inner_text().split()
        if len(t)>=3: break
        desk.wait_for_timeout(500)
    ok('bot answers', len(t)>=3, t)
    desk.wait_for_timeout(1200); desk.mouse.click(*at(0,1)); desk.wait_for_timeout(200); desk.mouse.click(*at(0,2)); desk.wait_for_timeout(900)
    t=desk.locator('.moves').inner_text(); ok('click move','a3' in t,t); desk.screenshot(path=f'{out}/{name}-game.png')
    # board tap on a phone
    go(phone,'openings'); phone.locator('.page a[href*="openings/"]').first.click(); phone.wait_for_timeout(1500); phone.screenshot(path=f'{out}/{name}-phone-line.png')
    go(desk,''); bells=desk.locator('.bells'); 
    if bells.count(): n=len(errs); bells.click(); desk.wait_for_timeout(500); ok('bells',len(errs)==n,errs[n:])
    print(name,b.version,'errors',errs,'bad',bad); b.close()
sys.exit(bool(bad))
