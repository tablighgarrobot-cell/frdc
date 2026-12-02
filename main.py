import os, asyncio, sqlite3, json
from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
TOKEN=os.getenv('BOT_TOKEN',''); OWNER=int(os.getenv('OWNER_ID','0')); CHANNEL=os.getenv('CHANNEL_ID',''); DB=os.getenv('DB_PATH','market.db')
if not TOKEN or not OWNER: raise RuntimeError('BOT_TOKEN و OWNER_ID را تنظیم کنید')
d=sqlite3.connect(DB,check_same_thread=False); d.row_factory=sqlite3.Row
d.executescript('''CREATE TABLE IF NOT EXISTS owners(tg INTEGER PRIMARY KEY); CREATE TABLE IF NOT EXISTS teams(id INTEGER PRIMARY KEY, tg INTEGER UNIQUE, name TEXT UNIQUE, active INTEGER DEFAULT 1); CREATE TABLE IF NOT EXISTS deals(id INTEGER PRIMARY KEY, player TEXT, pos TEXT, old INTEGER, new INTEGER, amount INTEGER, duration TEXT, status TEXT, turn INTEGER, proposer INTEGER);'''); d.execute('INSERT OR IGNORE INTO owners(tg) VALUES(?)',(OWNER,)); d.commit()
def q(s,a=(),one=False):
 c=d.execute(s,a); r=c.fetchall(); d.commit(); return (r[0] if r else None) if one else r
def team(uid): return q('SELECT * FROM teams WHERE tg=? AND active=1',(uid,),True)
def owner(uid): return bool(q('SELECT 1 FROM owners WHERE tg=?',(uid,),True))
def allowed(uid): return owner(uid) or bool(team(uid))
def kb(rows): return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=a,callback_data=b) for a,b in row] for row in rows])
def form(x):
 return f"⚽ <b>قرارداد #{x['id']}</b>\n\n🗣️ نام بازیکن: {x['player']}\n🤝 پست بازیکن: {x['pos']}\n✍️ تیم قبلی: {x['oldname']}\n🤝 تیم جدید: {x['newname']}\n💵 مبلغ: {x['amount']} کا\n📆 مدت قرارداد: {x['duration']}"
def deal(i): return q('SELECT d.*,a.name oldname,a.tg oldtg,b.name newname,b.tg newtg FROM deals d JOIN teams a ON a.id=d.old JOIN teams b ON b.id=d.new WHERE d.id=?',(i,),True)
class S(StatesGroup): uid=State(); name=State(); ownerid=State(); player=State(); pos=State(); dest=State(); amount=State(); duration=State(); edit=State(); swapname=State(); swapcash=State()
async def main():
 bot=Bot(TOKEN,default=DefaultBotProperties(parse_mode=ParseMode.HTML)); dp=Dispatcher()
 async def send(uid,text,markup=None):
  try: await bot.send_message(uid,text,reply_markup=markup)
  except Exception: pass
 async def channel(text):
  if CHANNEL:
   try: await bot.send_message(CHANNEL,text)
   except Exception: pass
 async def toturn(i):
  x=deal(i)
  await send(x['turn'], '📩 پیشنهاد قرارداد برای بررسی شماست!\n\n'+form(x),kb([[('✅ تأیید','ok:'+str(i)),('❌ لغو','cancel:'+str(i))],[('✏️ ویرایش','edit:'+str(i)),('🤝 طاق','swap:'+str(i))]]))
 @dp.message(CommandStart())
 async def start(m):
  if not allowed(m.from_user.id): return await m.answer('⛔ دسترسی شما ثبت نشده است؛ با مالک ربات تماس بگیرید.')
  rows=[[('📝 ثبت قرارداد','new'),('📊 آمار','stats')]]
  if owner(m.from_user.id): rows.append([('👑 پنل مدیریت','panel')])
  await m.answer('سلام! به بازار نقل‌وانتقالات خوش آمدی ⚽✨',reply_markup=kb(rows))
 @dp.message(Command('id'))
 async def getid(m):
  if owner(m.from_user.id): await m.answer(f'👑 آیدی عددی مالک: <code>{m.from_user.id}</code>')
  else: await m.answer('این دستور مخصوص مالک ربات است.')
 @dp.callback_query(F.data=='panel')
 async def panel(c):
  if not owner(c.from_user.id): return await c.answer('دسترسی ندارید',show_alert=True)
  await c.message.answer('👑 پنل مدیریت اصلی',reply_markup=kb([[('➕ افزودن تیم','adm:addteam'),('🗑️ حذف تیم','adm:remteam')],[('👑 افزودن مالک','adm:addowner'),('📋 تیم‌ها','adm:teams')],[('📑 قراردادها','adm:deals')]])); await c.answer()
 @dp.callback_query(F.data=='adm:addteam')
 async def adm_addteam(c,s):
  if not owner(c.from_user.id): return await c.answer('دسترسی ندارید',show_alert=True)
  await s.set_state(S.uid); await c.message.answer('🆔 آیدی عددی مدیر تیم را بفرست:'); await c.answer()
 @dp.message(S.uid)
 async def uid(m,s):
  if not owner(m.from_user.id): return
  if not (m.text or '').isdigit() or int(m.text)<=0: return await m.answer('آیدی باید عدد مثبت باشد؛ دوباره بفرست:')
  await s.update_data(uid=int(m.text)); await s.set_state(S.name); await m.answer('🏟️ نام تیم را بفرست:')
 @dp.message(S.name)
 async def name(m,s):
  if not owner(m.from_user.id): return
  z=await s.get_data(); n=(m.text or '').strip()
  if not n or len(n)>80: return await m.answer('نام تیم نامعتبر است.')
  try:
   q('INSERT INTO teams(tg,name) VALUES(?,?)',(z['uid'],n)); await m.answer('✅ تیم ثبت شد!'); await send(z['uid'],f'🎉 شما مدیر تیم «{n}» شدید. بازار نقل‌وانتقالات منتظر شماست ⚽')
  except: await m.answer('⚠️ این آیدی یا نام تیم قبلاً ثبت شده است.')
  await s.clear()
 @dp.callback_query(F.data=='adm:addowner')
 async def adm_addowner(c,s):
  if not owner(c.from_user.id): return await c.answer('دسترسی ندارید',show_alert=True)
  await s.set_state(S.ownerid); await c.message.answer('👑 آیدی عددی مالک دوم را بفرست:'); await c.answer()
 @dp.message(S.ownerid)
 async def ownerid(m,s):
  if not owner(m.from_user.id): return
  v=(m.text or '').strip()
  if not v.isdigit() or int(v)<=0:return await m.answer('آیدی باید عدد مثبت باشد.')
  q('INSERT OR IGNORE INTO owners(tg) VALUES(?)',(int(v),)); await s.clear(); await m.answer('✅ مالک اضافه شد.'); await send(int(v),'👑 شما به‌عنوان مالک ربات ثبت شدید.')
 @dp.callback_query(F.data=='adm:teams')
 async def adm_teams(c):
  if not owner(c.from_user.id):return await c.answer('دسترسی ندارید',show_alert=True)
  rows=q('SELECT * FROM teams WHERE active=1')
  await c.message.answer('🏟️ تیم‌های ثبت‌شده\n'+('\n'.join(f"{x['name']} — <code>{x['tg']}</code>" for x in rows) or 'تیمی ثبت نشده'))
  await c.answer()
 @dp.callback_query(F.data=='adm:remteam')
 async def adm_remteam(c):
  if not owner(c.from_user.id):return await c.answer('دسترسی ندارید',show_alert=True)
  rows=q('SELECT * FROM teams WHERE active=1')
  if not rows:return await c.answer('تیمی ثبت نشده',show_alert=True)
  await c.message.answer('🗑️ تیم موردنظر برای حذف را انتخاب کن:',reply_markup=kb([[(x['name'],'adm:del:'+str(x['tg']))] for x in rows])); await c.answer()
 @dp.callback_query(F.data.startswith('adm:del:'))
 async def adm_delteam(c):
  if not owner(c.from_user.id):return await c.answer('دسترسی ندارید',show_alert=True)
  tid=int(c.data.rsplit(':',1)[1]); q('UPDATE teams SET active=0 WHERE tg=?',(tid,)); await c.message.answer('🗑️ تیم غیرفعال شد.'); await c.answer()
 @dp.callback_query(F.data=='adm:deals')
 async def adm_deals(c):
  if not owner(c.from_user.id):return await c.answer('دسترسی ندارید',show_alert=True)
  rows=q('SELECT * FROM deals ORDER BY id DESC LIMIT 20')
  await c.message.answer('📑 قراردادهای اخیر\n'+('\n'.join(f"#{x['id']} {x['player']} — {x['status']}" for x in rows) or 'قراردادی نیست')); await c.answer()
 @dp.callback_query(F.data=='new')
 async def new(c,s):
  t=team(c.from_user.id)
  if not t:return await c.answer('فقط مدیر تیم ثبت‌شده.',show_alert=True)
  await s.update_data(old=t['id']); await s.set_state(S.player); await c.message.answer('🗣️ نام بازیکن را بنویس:'); await c.answer()
 @dp.message(S.player)
 async def player(m,s): await s.update_data(player=(m.text or '').strip()); await s.set_state(S.pos); await m.answer('🤝 پست بازیکن را بنویس:')
 @dp.message(S.pos)
 async def pos(m,s):
  await s.update_data(pos=(m.text or '').strip()); z=await s.get_data(); ts=q('SELECT * FROM teams WHERE active=1 AND id<>?',(z['old'],)); await s.set_state(S.dest); await m.answer('🏟️ تیم مقصد را انتخاب کن:',reply_markup=kb([[(t['name'],'dest:'+str(t['id']))] for t in ts]))
 @dp.callback_query(F.data.startswith('dest:'))
 async def dest(c,s):
  if not team(c.from_user.id):return await c.answer('دسترسی ندارید',show_alert=True)
  await s.update_data(new=int(c.data.split(':')[1])); await s.set_state(S.amount); await c.message.answer('💵 مبلغ را فقط عدد وارد کن (مثلاً 10000):'); await c.answer()
 @dp.message(S.amount)
 async def amount(m,s):
  v=(m.text or '').replace(',','').strip()
  if not v.isdigit():return await m.answer('فقط عدد وارد کن؛ مثلاً 10000')
  await s.update_data(amount=int(v)); await s.set_state(S.duration); await m.answer('📆 مدت قرارداد را بنویس:')
 @dp.message(S.duration)
 async def duration(m,s):
  z=await s.get_data(); old=q('SELECT * FROM teams WHERE id=?',(z['old'],),True); new=q('SELECT * FROM teams WHERE id=?',(z['new'],),True)
  cur=d.execute('INSERT INTO deals(player,pos,old,new,amount,duration,status,turn,proposer) VALUES(?,?,?,?,?,?,?,?,?)',(z['player'],z['pos'],z['old'],z['new'],z['amount'],(m.text or '').strip(),'pending',new['tg'],m.from_user.id)); d.commit(); i=cur.lastrowid; await s.clear(); await m.answer('🚀 پیشنهاد برای تیم مقصد ارسال شد!'); await toturn(i)
 @dp.callback_query(F.data.startswith('ok:'))
 async def ok(c):
  i=int(c.data.split(':')[1]); x=deal(i)
  if not x or x['turn']!=c.from_user.id:return await c.answer('این قرارداد برای شما نیست.',show_alert=True)
  if x['status']=='pending':
   q('UPDATE deals SET status="confirming",turn=? WHERE id=?',(x['proposer'],i)); await send(x['proposer'],'🤝 تیم مقصد پذیرفت؛ تأیید نهایی کن:\n\n'+form(x),kb([[('✅ نهایی‌سازی','final:'+str(i)),('❌ لغو','cancel:'+str(i))]]))
  elif x['status']=='counter':
   q('UPDATE deals SET status="confirming",turn=? WHERE id=?',(x['proposer'],i)); await send(x['proposer'],'🤝 پیشنهاد اصلاح‌شده پذیرفته شد؛ نهایی کن:\n\n'+form(x),kb([[('✅ نهایی‌سازی','final:'+str(i)),('❌ لغو','cancel:'+str(i))]]))
  await c.answer('ثبت شد')
 @dp.callback_query(F.data.startswith('final:'))
 async def final(c):
  i=int(c.data.split(':')[1]); x=deal(i)
  if not x or x['turn']!=c.from_user.id or x['status']!='confirming':return await c.answer('در انتظار تأیید شما نیست',show_alert=True)
  q('UPDATE deals SET status="completed" WHERE id=?',(i,)); await channel('🎉 <b>قرارداد نهایی شد!</b>\n\n'+form(x)); await send(x['oldtg'],'🎉 قرارداد نهایی شد!\n'+form(x)); await send(x['newtg'],'🎉 قرارداد نهایی شد!\n'+form(x)); await c.answer('نهایی شد!')
 @dp.callback_query(F.data.startswith('cancel:'))
 async def cancel(c):
  i=int(c.data.split(':')[1]); x=deal(i)
  if not x or c.from_user.id not in (x['oldtg'],x['newtg'],OWNER) or x['status'] in ('completed','cancelled'):return await c.answer('لغو ممکن نیست',show_alert=True)
  q('UPDATE deals SET status="cancelled" WHERE id=?',(i,)); await channel(f'❌ قرارداد شماره {i} لغو شد.\n🗣️ بازیکن: {x["player"]}\n✍️ تیم قبلی: {x["oldname"]}\n🤝 تیم جدید: {x["newname"]}\n💵 مبلغ: {x["amount"]} کا'); await send(x['oldtg'],f'❌ قرارداد #{i} لغو شد'); await send(x['newtg'],f'❌ قرارداد #{i} لغو شد'); await c.answer('لغو شد')
 @dp.callback_query(F.data.startswith('edit:'))
 async def edit(c,s):
  i=int(c.data.split(':')[1]); x=deal(i)
  if not x or x['turn']!=c.from_user.id:return await c.answer('این پیشنهاد برای شما نیست',show_alert=True)
  await s.update_data(i=i); await s.set_state(S.edit); await c.message.answer('✏️ مقدار جدید را بفرست؛ برای ویرایش مبلغ فقط عدد بفرست. (این ویرایش، مبلغ را تغییر می‌دهد)'); await c.answer()
 @dp.message(S.edit)
 async def editval(m,s):
  v=(m.text or '').replace(',','').strip(); z=await s.get_data(); x=deal(z['i'])
  if not v.isdigit() or not x or x['turn']!=m.from_user.id:return await m.answer('عدد معتبر یا دسترسی لازم نیست.')
  other=x['oldtg'] if m.from_user.id==x['newtg'] else x['newtg']; q('UPDATE deals SET amount=?,status="counter",turn=? WHERE id=?',(int(v),other,z['i'])); await s.clear(); await m.answer('✏️ مبلغ اصلاح شد و برای طرف مقابل رفت.'); await toturn(z['i'])
 @dp.callback_query(F.data.startswith('swap:'))
 async def swap(c,s):
  i=int(c.data.split(':')[1]); x=deal(i)
  if not x or x['turn']!=c.from_user.id:return await c.answer('این پیشنهاد برای شما نیست',show_alert=True)
  await s.update_data(i=i); await s.set_state(S.swapname); await c.message.answer('🤝 نام بازیکنی را که در طاق می‌خواهی بنویس:'); await c.answer()
 @dp.message(S.swapname)
 async def swapname(m,s): await s.update_data(swap=(m.text or '').strip()); await s.set_state(S.swapcash); await m.answer('💵 مبلغ اضافه؟ فقط عدد؛ برای بدون پول 0 بفرست:')
 @dp.message(S.swapcash)
 async def swapcash(m,s):
  v=(m.text or '').strip(); z=await s.get_data(); x=deal(z['i'])
  if not v.isdigit() or not x or x['turn']!=m.from_user.id:return await m.answer('فقط عدد وارد کن.')
  other=x['oldtg'] if m.from_user.id==x['newtg'] else x['newtg']; q('UPDATE deals SET player=?,pos=?,amount=?,status="counter",turn=? WHERE id=?',(x['player']+' ↔ '+z['swap'],'طاق بازیکن',int(v),other,z['i'])); await s.clear(); await m.answer('🤝 پیشنهاد طاق برای طرف مقابل ارسال شد!'); await toturn(z['i'])
 @dp.callback_query(F.data=='stats')
 async def stats(c):
  if not allowed(c.from_user.id):return await c.answer('دسترسی ندارید',show_alert=True)
  await c.message.answer(f"📊 تیم‌ها: {q('SELECT COUNT(*) n FROM teams WHERE active=1',one=True)['n']}\n🤝 قراردادهای نهایی: {q('SELECT COUNT(*) n FROM deals WHERE status=\"completed\"',one=True)['n']}"); await c.answer()
 @dp.message()
 async def fallback(m):
  if not allowed(m.from_user.id):return await m.answer('⛔ دسترسی شما ثبت نشده است.')
  await m.answer('از منوی ربات استفاده کن ⚽')
 app=web.Application(); app.router.add_get('/',lambda r:web.Response(text='OK')); app.router.add_get('/health',lambda r:web.Response(text='OK')); runner=web.AppRunner(app); await runner.setup(); await web.TCPSite(runner,'0.0.0.0',int(os.getenv('PORT','10000'))).start(); await dp.start_polling(bot)
if __name__=='__main__': asyncio.run(main())
