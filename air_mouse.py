"""Wayland air mouse: camera hand tracking with a holographic HUD."""
import asyncio, secrets, time
from math import hypot, sqrt
import cv2, mediapipe as mp, numpy as np
from dbus_next import Message, MessageType, Variant
from dbus_next.aio import MessageBus
from dbus_next.constants import BusType
from dbus_next.errors import DBusError
PORTAL="org.freedesktop.portal.Desktop"; PATH="/org/freedesktop/portal/desktop"; REMOTE="org.freedesktop.portal.RemoteDesktop"
PTR,KEY=2,1; LEFT,RIGHT=272,273; META,CTRL,SHIFT,A,EQUAL,MINUS=125,29,42,30,13,12; PINCH=.28; GAIN=2.4
CYAN=(255,226,65); DIM=(130,112,30); TITLE="AIR MOUSE // HOLOGRAPHIC INTERFACE"

class WaylandPointer:
    def __init__(self,bus): self.bus=bus; self.loop=asyncio.get_running_loop(); self.session=None; self.waiters={}; self.pending={}
    @classmethod
    async def open(cls):
        self=cls(await MessageBus(bus_type=BusType.SESSION).connect())
        try:
            await self.bus.call(Message(destination="org.freedesktop.DBus",path="/org/freedesktop/DBus",interface="org.freedesktop.DBus",member="AddMatch",signature="s",body=["type='signal',interface='org.freedesktop.portal.Request',member='Response'"]))
            self.bus.add_message_handler(self.response)
            r=await self.call("CreateSession","a{sv}",[dict(handle_token=Variant("s",secrets.token_hex(8)),session_handle_token=Variant("s",secrets.token_hex(8)))])
            code,res=await self.wait(r.body[0]); self.check(code); self.session=res["session_handle"].value
            r=await self.call("SelectDevices","oa{sv}",[self.session,dict(handle_token=Variant("s",secrets.token_hex(8)),types=Variant("u",PTR|KEY),persist_mode=Variant("u",1))]); code,_=await self.wait(r.body[0]); self.check(code)
            r=await self.call("Start","osa{sv}",[self.session,"",dict(handle_token=Variant("s",secrets.token_hex(8)))]); code,res=await self.wait(r.body[0]); self.check(code)
            if not res.get("devices") or res["devices"].value&(PTR|KEY)!=(PTR|KEY): raise RuntimeError("The desktop did not grant pointer and keyboard control.")
            return self
        except BaseException:
            await self.close(); raise
    async def call(self,member,sig,body): return await self.bus.call(Message(destination=PORTAL,path=PATH,interface=REMOTE,member=member,signature=sig,body=body))
    def response(self,m):
        if m.message_type==MessageType.SIGNAL and m.interface=="org.freedesktop.portal.Request" and m.member=="Response":
            result=tuple(m.body); f=self.waiters.pop(m.path,None)
            if f: f.set_result(result)
            else: self.pending[m.path]=result
        return False
    async def wait(self,path):
        if path in self.pending: return self.pending.pop(path)
        f=self.loop.create_future(); self.waiters[path]=f
        try: return await asyncio.wait_for(f,180)
        finally: self.waiters.pop(path,None)
    @staticmethod
    def check(code):
        if code: raise RuntimeError("Desktop control permission was cancelled." if code==1 else "The desktop could not start pointer control.")
    async def move(self,x,y): await self.call("NotifyPointerMotion","oa{sv}dd",[self.session,{},x,y])
    async def button(self,b,down): await self.call("NotifyPointerButton","oa{sv}iu",[self.session,{},b,int(down)])
    async def click(self,b=LEFT): await self.button(b,True); await self.button(b,False)
    async def scroll(self,y): await self.call("NotifyPointerAxis","oa{sv}dd",[self.session,{"finish":Variant("b",True)},0.,y])
    async def key(self,k,down): await self.call("NotifyKeyboardKeycode","oa{sv}iu",[self.session,{},k,int(down)])
    async def shortcut(self,*keys):
        for k in keys: await self.key(k,True)
        for k in reversed(keys): await self.key(k,False)
    async def zoom(self,plus): await self.shortcut(CTRL,*((SHIFT,EQUAL) if plus else (MINUS,)))
    async def close(self):
        try:
            if self.session: await self.bus.call(Message(destination=PORTAL,path=self.session,interface="org.freedesktop.portal.Session",member="Close"))
        finally: self.bus.disconnect()

def dist(a,b,aspect=1): return sqrt(((a.x-b.x)*aspect)**2+(a.y-b.y)**2+((a.z-b.z)*aspect)**2)
def bend(p,a,b,c,aspect):
    u=np.array([(p[a].x-p[b].x)*aspect,p[a].y-p[b].y,(p[a].z-p[b].z)*aspect]); v=np.array([(p[c].x-p[b].x)*aspect,p[c].y-p[b].y,(p[c].z-p[b].z)*aspect]); return float(u@v/max(np.linalg.norm(u)*np.linalg.norm(v),1e-6))
def palm(p): return ((p[0].x+p[5].x+p[17].x)/3,(p[0].y+p[5].y+p[17].y)/3)
def mode(p,aspect):
    scale=dist(p[0],p[9],aspect)
    if scale<.075: return "move"
    joints=((5,6,7,8),(9,10,11,12),(13,14,15,16),(17,18,19,20))
    reach=[dist(p[a],p[d],aspect)/max(dist(p[a],p[b],aspect),1e-4) for a,b,_,d in joints]
    bends=[bend(p,a,b,c,aspect) for a,b,c,_ in joints]
    ext=[r>1.85 and b<-.70 for r,b in zip(reach,bends)]; curl=[r<1.60 and b>-.60 for r,b in zip(reach,bends)]
    width=max(dist(p[5],p[17],aspect),1e-4); thumb=dist(p[4],p[5],aspect)/width
    if all(ext) and thumb>.72 and dist(p[8],p[20],aspect)/width>1.15: return "launcher"
    if all(curl) and dist(p[4],p[9],aspect)/width<.65: return "dashboard"
    if all(dist(p[4],p[t],aspect)/scale<.36 for t in (8,12,16)): return "right"
    if reach[0]>1.85 and reach[1]>1.85 and reach[2]<=1.85 and reach[3]<=1.85: return "scroll"
    if dist(p[4],p[8],aspect)/scale<PINCH: return "pinch"
    return "move"
def label(im,s,xy,scale=.42,col=CYAN,thick=1): cv2.putText(im,s,xy,cv2.FONT_HERSHEY_DUPLEX,scale,col,thick,cv2.LINE_AA)
def hud(frame,current,landmarks,n):
    h,w=frame.shape[:2]; tint=np.zeros_like(frame); tint[:]=(30,16,3); frame=cv2.addWeighted(frame,.78,tint,.22,0); o=frame.copy()
    for x in range(32,w,64): cv2.line(o,(x,0),(x,h),(52,45,12),1)
    for y in range(32,h,64): cv2.line(o,(0,y),(w,y),(52,45,12),1)
    cv2.rectangle(o,(14,14),(w-15,h-15),DIM,1)
    cv2.rectangle(o,(28,30),(min(w-50,338),146),(8,22,8),-1); cv2.rectangle(o,(28,30),(min(w-50,338),146),DIM,1)
    label(o,"AIR MOUSE  /  MARK IV",(44,58),.60,CYAN,2); label(o,"WAYLAND CONTROL LINK : ACTIVE",(44,83),.36,(170,220,90)); label(o,"GESTURE MODE : "+current.upper(),(44,108),.40); label(o,"CAMERA TRACKING : ONLINE",(44,132),.36)
    panel_w=min(246,w-56); x=w-panel_w-28; cv2.rectangle(o,(x,30),(x+panel_w,244),(8,22,8),-1); cv2.rectangle(o,(x,30),(x+panel_w,244),DIM,1); label(o,"GESTURE INTERFACE",(x+12,57),.42)
    for i,(a,b) in enumerate((("PINCH","LEFT CLICK / HOLD = DRAG"),("3 FINGER PINCH","RIGHT CLICK"),("2 FINGERS","SCROLL"),("2 HANDS","SPREAD / ZOOM"),("OPEN PALM","APP LAUNCHER"),("CLOSED FIST","SYSTEM OVERVIEW"))): label(o,a,(x+12,82+25*i),.30,(170,220,90)); label(o,b,(x+12,95+25*i),.27)
    y=158+(n*4)%max(1,h-190); cv2.line(o,(24,y),(w-24,y),(90,80,20),1); frame=cv2.addWeighted(o,.62,frame,.38,0)
    for hand in landmarks: mp.solutions.drawing_utils.draw_landmarks(frame,hand,mp.solutions.hands.HAND_CONNECTIONS,mp.solutions.drawing_utils.DrawingSpec(color=CYAN,thickness=2,circle_radius=2),mp.solutions.drawing_utils.DrawingSpec(color=(165,170,35),thickness=2))
    if landmarks:
        p=landmarks[0].landmark[8]; cx,cy=int(p.x*w),int(p.y*h); r=26+n%12; cv2.circle(frame,(cx,cy),r,CYAN,1,cv2.LINE_AA); cv2.circle(frame,(cx,cy),7,CYAN,1,cv2.LINE_AA); cv2.ellipse(frame,(cx,cy),(r+10,r+10),0,210,320,CYAN,2)
    label(frame,"LOCAL VISION / Q OR ESC TO DISENGAGE",(28,h-28),.36); return frame

async def main():
    cam=cv2.VideoCapture(0)
    if not cam.isOpened(): raise SystemExit("Could not open camera 0. Close other camera apps and try again.")
    pointer=None
    try:
        print("Allow Air Mouse pointer and keyboard control in the desktop prompt."); pointer=await WaylandPointer.open(); prev=smooth=None; pinch_at=None; left_down=right_done=False; scroll_prev=zoom_prev=None; last_zoom=0.; candidate=None; since=0.; fired=None; n=0; preview=True
        try: cv2.namedWindow(TITLE,cv2.WINDOW_NORMAL); cv2.resizeWindow(TITLE,960,720)
        except cv2.error: preview=False; print("HUD window unavailable; press Ctrl+C to quit.")
        with mp.solutions.hands.Hands(max_num_hands=2,min_detection_confidence=.65,min_tracking_confidence=.6) as hands:
            while True:
                ok,frame=cam.read()
                if not ok: break
                frame=cv2.flip(frame,1); found=hands.process(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)).multi_hand_landmarks or []; now=time.monotonic()
                if len(found)>=2:
                    if left_down: await pointer.button(LEFT,False)
                    pinch_at,left_down,right_done=None,False,False; scroll_prev=None; a,b=map(lambda h:palm(h.landmark),found[:2]); spread=hypot((a[0]-b[0])*frame.shape[1],(a[1]-b[1])*frame.shape[0])
                    if zoom_prev is not None and abs(spread-zoom_prev)>14 and now-last_zoom>.35: await pointer.zoom(spread>zoom_prev); last_zoom=now
                    zoom_prev=spread; current="zoom"; prev=smooth=None; fired=None
                elif found:
                    zoom_prev=None; p=found[0].landmark; current=mode(p,frame.shape[1]/frame.shape[0])
                    if current!=candidate: candidate,since=current,now
                    if current in ("move","pinch","right"):
                        cur=(p[8].x,p[8].y); smooth=cur if smooth is None else (smooth[0]+(cur[0]-smooth[0])*.45,smooth[1]+(cur[1]-smooth[1])*.45)
                        if prev:
                            dx=(smooth[0]-prev[0])*frame.shape[1]*GAIN; dy=(smooth[1]-prev[1])*frame.shape[0]*GAIN
                            if abs(dx)>=.8 or abs(dy)>=.8: await pointer.move(dx,dy)
                        prev=smooth
                    else: prev=smooth=None
                    if current=="scroll":
                        cy=(p[8].y+p[12].y)/2
                        if scroll_prev is not None and abs(cy-scroll_prev)*frame.shape[0]*1.7>=1: await pointer.scroll((cy-scroll_prev)*frame.shape[0]*1.7)
                        scroll_prev=cy
                    else: scroll_prev=None
                    if current=="right":
                        if pinch_at is not None:
                            if left_down: await pointer.button(LEFT,False)
                            pinch_at,left_down=None,False
                        if not right_done and now-since>=.14: await pointer.click(RIGHT); right_done=True
                    else: right_done=False
                    if current=="pinch":
                        if pinch_at is None: pinch_at=now; left_down=False
                        elif not left_down and now-pinch_at>=.22: await pointer.button(LEFT,True); left_down=True
                    elif pinch_at is not None:
                        if left_down: await pointer.button(LEFT,False)
                        elif current=="move": await pointer.click()
                        pinch_at,left_down=None,False
                    if current in ("launcher","dashboard") and now-since>=.65 and fired!=current:
                        await pointer.shortcut(META,A) if current=="launcher" else await pointer.shortcut(META); fired=current
                    elif current not in ("launcher","dashboard"): fired=None
                else:
                    current="idle"; prev=smooth=scroll_prev=zoom_prev=None; candidate,since=(current,now) if current!=candidate else (candidate,since); right_done=False
                    if left_down: await pointer.button(LEFT,False)
                    pinch_at,left_down=None,False; fired=None
                if preview:
                    try: cv2.imshow(TITLE,hud(frame,current,found,n)); key=cv2.waitKey(1)&255
                    except cv2.error: preview=False; print("HUD window unavailable; press Ctrl+C in the terminal to quit."); key=0
                    if key in (ord("q"),27): break
                n+=1
    except DBusError as e: raise SystemExit(f"Wayland desktop control failed: {e.text}") from e
    except (RuntimeError,asyncio.TimeoutError) as e: raise SystemExit(str(e) or "Timed out waiting for desktop permission.") from e
    finally:
        cam.release()
        try: cv2.destroyAllWindows()
        except cv2.error: pass
        if pointer:
            try: await pointer.close()
            except DBusError: pass
if __name__=="__main__": asyncio.run(main())
