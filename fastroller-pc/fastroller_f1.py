"""F1 25 UDP v3. Build labelled dashboard cells off the input path."""
import math
import struct
import time

SIZES = {1:753, 2:1285, 5:1133, 6:1352, 7:1239, 10:1041, 11:1460}
ORDER = (2, 3, 0, 1)
CORNERS = ('FL', 'FR', 'RL', 'RR')
NA = '--'


def clock(ms):
    return f'{ms//60000}:{ms%60000/1000:06.3f}' if ms else NA


def shift_lights(bits, percentage, rpm, maximum):
    """Prefer the game’s explicit light pattern, then rev percentage."""
    if bits & 0x7fff:
        return bits & 0x7fff
    if 0 < percentage <= 100:
        count = (percentage*15+99)//100
    else:
        # Approximate the upper rev range only when both game fields are empty.
        limit = maximum if maximum and maximum >= 4000 else 15000
        count = round((rpm/limit-.55)*40)
    return (1 << max(0,min(15,count))) - 1


def heat(n):
    return 'blue' if n < 80 else 'green' if n <= 105 else 'orange' if n <= 115 else 'red'


DEFAULTS = dict(order="01234567", swipe=.12, timeout=0, brightness=1, accent=0x68e5f5,
                lights=[0x60ef85,0xff495c,0xa592ff], fahrenheit=False, warnings=True, keyboard=False)


class Dashboard:
    style = DEFAULTS
    preview = 0

    @classmethod
    def configure(cls, settings):
        if not isinstance(settings,dict):
            return
        s = {**DEFAULTS, **settings}
        order = s['order']
        if 'keyboard' not in settings and order == '012345':
            s['order'] = order = '01234567'
        if (not isinstance(order,str) or not order or len(order)>8 or len(set(order))!=len(order)
                or any(c not in '01234567' for c in order)):
            raise ValueError('Use each page number at most once.')
        if not (.05<=s['swipe']<=.5 and 0<=s['timeout']<=120 and .2<=s['brightness']<=1):
            raise ValueError('Check brightness, swipe and return time.')
        if len(s['lights'])!=3 or not all(isinstance(c,int) and 0<=c<=0xffffff for c in [s['accent'],*s['lights']]):
            raise ValueError('Enter four six-digit hex colours.')
        cls.style = {k:s[k] for k in DEFAULTS}

    def sample(self):
        demo = Dashboard()
        now = time.monotonic()
        for k,size in SIZES.items():
            demo.records[k] = now,bytearray(size-29)
        tel = demo.records[6][1]
        struct.pack_into('<H',tel,0,294)
        struct.pack_into('<bHBBH4H4B4BH4f',tel,15,7,11400,1,89,8191,544,541,675,678,
                         94,95,91,92,99,98,94,96,108,21.3,21.2,23.4,23.6)
        count = int(now*9)%16
        struct.pack_into('<HBBH',tel,16,8000+count*390,1,0,(1<<count)-1)
        status = demo.records[7][1]
        status[3],status[26],status[27] = 55,17,6
        for i,n in [(5,48.1),(13,.8),(37,3040000)]:
            struct.pack_into('<f',status,i,n)
        demo.records[5][1][2] = 60
        demo.records[1][1][3] = 52
        demo.records[1][1][653:655] = bytes([19,23])
        lap = demo.records[2][1]
        lap[32:34] = bytes([2,12])
        struct.pack_into('<IIHBHB',lap,0,89432,65214,28791,0,30900,0)
        history = demo.records[11][1]
        history[3] = 1
        struct.pack_into('<I',history,8,89000)
        struct.pack_into('<4f',demo.records[10][1],0,24,26,18,21)
        frame = demo.render(0,now)
        frame['alert'] = 'DEMO'
        return frame

    def __init__(self):
        self.key = None
        self.records = {}
        self.frame = None
        self.updated = 0

    def feed(self, data):
        if len(data) < 29 or data[:2] != b'\xe9\x07':
            return
        kind, car = data[6], data[27]
        if len(data) != SIZES.get(kind) or car >= 22:
            return
        body = data[29:]
        if kind == 11 and body[0] != car:
            return
        now = time.monotonic()
        key = data[7:15], car
        if self.key != key:
            self.key, self.frame = key, None
            self.records.clear()
            self.updated = 0
        self.records[kind] = now, body
        if kind == 6 and now-self.updated >= .09:
            self.frame = self.render(car, now)
            self.updated = now

    def read(self):
        if time.monotonic() < self.preview:
            if getattr(self,'sample_time',0)+.15 < time.monotonic():
                self.sample_frame = self.sample()
                self.sample_time = time.monotonic()
            return self.sample_frame
        return self.frame if time.monotonic()-self.updated < 2 else None

    def render(self, car, now):
        packets = {k:v for k,(t,v) in self.records.items() if now-t < (12 if k in (5,11) else 3)}

        def get(k, i, fmt='B', stride=0, index=car):
            if k not in packets:
                return None
            n = struct.unpack_from('<'+fmt, packets[k], i+stride*index)[0]
            return n if math.isfinite(n) and abs(n)<1e10 else None

        def val(n, suffix='', fmt=''):
            return format(n, fmt)+suffix if n is not None else NA

        def tel(i, fmt='B'):
            return get(6,i,fmt,60)

        def status(i, fmt='B'):
            return get(7,i,fmt,55)

        def lap(i, fmt='B', index=car):
            return get(2,i,fmt,57,index)

        def split(i, index=car):
            return (lap(i,'H',index) or 0)+60000*(lap(i+2,index=index) or 0)

        pos = lap(32)
        behind = next((split(14,i) for i in range(22) if pos and lap(32,index=i)==pos+1),0)
        best_no = get(11,3)
        best = get(11,8+(best_no-1)*14,'I') if best_no and best_no<=100 else None
        last = lap(0,'I')
        delta = f'{(last-best)/1000:+.3f}' if last and best else NA
        compound = {16:'Soft',17:'Medium',18:'Hard',7:'Inter',8:'Wet'}.get(status(26),NA)
        energy = status(37,'f')
        ers = max(0,min(100,round(energy/40000))) if energy is not None else None
        gear = {-1:'R',0:'N'}.get(tel(15,'b'),str(tel(15,'b')))
        drs = 'OPEN' if tel(18) else 'READY' if status(22) else 'OFF'
        main = [('KM/H',str(tel(0,'H'))),('LAP TIME',clock(lap(4,'I'))),('LAST VS BEST',delta),
                ('LAP',val(lap(33))+'/'+val(get(1,3))),('GEAR',gear),('POS',val(pos)),
                ('FRONT BB',val(status(3),'%')),('DRS',drs,'green' if drs!='OFF' else ''),('DIFF',val(get(5,2,'B',50),'%'))]
        tyres, temps = [], []
        for corner,i in zip(CORNERS,ORDER):
            wear = val(get(10,i*4,'f',46),'%','.0f')
            tyres.append((corner+' WEAR / PSI',wear+'  '+val(tel(40+4*i,'f'),'', '.1f')))
            temps.append((corner+' BRAKE',str(tel(22+2*i,'H'))+'°'))
        for corner,i in zip(CORNERS,ORDER):
            cell = (corner+' SURF / CORE',f'{tel(30+i)}° / {tel(34+i)}°',heat(tel(34+i)))
            tyres.append(cell)
            temps.append(cell)
        # Keep each tyre's readings together, front pair above rear.
        def wheels(rows,center):
            return [rows[0],rows[1],center,rows[4],rows[5],rows[2],rows[3],rows[6],rows[7]]
        tyres = wheels(tyres,('TYRE',compound))
        temps = wheels(temps,('ENGINE',str(tel(38,'H'))+'°'))
        damage = [(label,val(get(10,i,'B',46),'%')) for i,label in enumerate(
            ['FL WING','FR WING','REAR WING','FLOOR','DIFFUSER','SIDEPOD','DRS FAULT','ERS FAULT','GEARBOX','ENGINE'],28) if i!=35]
        damage[6] = ('DRS / ERS FAULT',val(get(10,34,'B',46))+' / '+val(get(10,35,'B',46)))
        strategy = [('FUEL KG',val(status(5,'f'),'','.1f')),('LAPS +/-',val(status(13,'f'),'','+.2f')),
                    ('AGE',val(status(27),' laps')),('IDEAL PIT',val(get(1,653) or None)),('LATEST PIT',val(get(1,654) or None)),
                    ('TYRE',compound),('WEATHER',dict(enumerate(['Clear','Clouds','Overcast','Light rain','Heavy rain','Storm'])).get(get(1,0),NA)),
                    ('TRACK',val(get(1,1,'b'),'°')),('AIR',val(get(1,2,'b'),'°'))]
        previous = lap(33)
        third = get(11,8+(previous-2)*14+10,'H') if previous and 2<=previous<=101 else None
        if third is not None:
            third += 60000*get(11,8+(previous-2)*14+12)
        timing = [('CURRENT',clock(lap(4,'I'))),('LAST',clock(last)),('BEST',clock(best)),
                  ('S1',clock(split(8))),('S2',clock(split(11))),('LAST S3',clock(third)),
                  ('AHEAD',clock(split(14)) if pos!=1 else NA),('LEADER',clock(split(17))),('BEHIND',clock(behind))]
        engine = [(label,val(get(10,i,'B',46),'%')) for i,label in enumerate(
            ('DAMAGE','MGU-H WEAR','ES WEAR','CE WEAR','ICE WEAR','MGU-K WEAR','TURBO WEAR'),37)]
        engine.extend([('ENGINE TEMP',str(tel(38,'H'))+'°'),
                       ('STATE',NA if 10 not in packets else 'BLOWN' if get(10,44,'B',46)
                        else 'SEIZED' if get(10,45,'B',46) else 'OK')])
        pages = [main,tyres,temps,damage,strategy,timing,engine,[]]
        style = self.style
        if style['fahrenheit']:
            import re
            for rows in pages:
                for j,(label,value,*tint) in enumerate(rows):
                    rows[j] = (label,re.sub(r'(-?\d+)°',lambda m:str(round(int(m[1])*1.8+32))+'°F',value),*tint)
        return dict(style=style, pages=pages, leds=shift_lights(tel(20,'H'),tel(19),tel(16,'H'),status(17,'H')), rpm=tel(16,'H'),
                    ers=ers, alert='' if not style['warnings'] else 'PIT LIMITER' if status(4) else 'HOT TYRES' if max(tel(34+i) for i in ORDER)>115 else '')
