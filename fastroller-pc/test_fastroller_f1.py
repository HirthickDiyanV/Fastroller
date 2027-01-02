import struct
import unittest
from fastroller_f1 import Dashboard, SIZES, shift_lights


def packet(kind, session=1, car=5):
    data = bytearray(SIZES[kind])
    struct.pack_into('<H4xBQ', data, 0, 2025, kind, session)
    data[27] = car
    return data


class DashboardTest(unittest.TestCase):
    def test_player_and_corner_order(self):
        dash = Dashboard()
        status = packet(7)
        status[29+55*5+3] = 56
        dash.feed(status)
        lap = packet(2)
        lap[29+57*5+32] = 3
        lap[29+57*7+32] = 4
        struct.pack_into('<H',lap,29+57*7+14,845)
        dash.feed(lap)
        damage = packet(10)
        struct.pack_into('<4f',damage,29+46*5,11,22,33,44)
        damage[29+46*5+41] = 31
        dash.feed(damage)
        session = packet(1)
        session[682:684] = bytes([10,14])
        dash.feed(session)
        data = packet(6)
        base = 29+60*5
        struct.pack_into('<H',data,base,302)
        struct.pack_into('<4B4B',data,base+30,90,91,92,93,75,85,110,116)
        dash.feed(data)
        pages = dash.read()['pages']
        self.assertEqual([len(row) for row in pages],[9]*7+[0])
        self.assertEqual(pages[6][4][1],'31%')
        self.assertEqual(pages[0][0][1],'302')
        self.assertEqual(pages[0][6][1],'56%')
        self.assertEqual(pages[1][0][1],'33%  0.0')
        self.assertEqual([pages[1][i][2] for i in (3,4,7,8)],['orange','red','blue','green'])
        self.assertEqual(pages[4][3][1],'10')
        self.assertEqual(pages[5][8][1],'0:00.845')
        dash.feed(packet(6,session=2))
        self.assertEqual(dash.read()['pages'][0][6][1],'--')
        dash.updated -= 3
        self.assertIsNone(dash.read())

    def test_lights(self):
        self.assertEqual(shift_lights(0x422,100,12000,14000),0x422)
        self.assertEqual(shift_lights(0,100,0,0),32767)
        self.assertEqual(shift_lights(0,50,0,0),255)
        self.assertEqual(shift_lights(0,0,0,None),0)
        self.assertGreater(shift_lights(0,0,11200,14000),0)
        dash=Dashboard()
        data=packet(6)
        data[29+60*5+19]=80
        dash.feed(data)
        self.assertEqual(dash.read()['leds'],4095)

    def test_invalid(self):
        dash = Dashboard()
        for kind in SIZES:
            dash.feed(packet(kind)[:-1])
            dash.feed(packet(kind,car=22))
        self.assertIsNone(dash.read())

    def test_display_options(self):
        self.addCleanup(Dashboard.configure, Dashboard.style)
        Dashboard.configure(dict(order='10',fahrenheit=True))
        self.assertIn('°F', Dashboard().sample()['pages'][1][3][1])
        with self.assertRaises(ValueError):
            Dashboard.configure(dict(order='77'))


if __name__ == '__main__':
    unittest.main()
