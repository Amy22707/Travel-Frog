"""Regression checks for vase lifetimes, compost timing and Gallery travel."""

import asyncio
import json
import tempfile
import time
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch

from desktop.saves import new_state, export_save, import_save
from server import server as game


class LocalFixTests(unittest.TestCase):
    def test_pending_term_foods_follow_term_names_without_reissuing_claims(self):
        state = new_state()
        pairs = [(35, 20), (21, 36), (22, 37), (38, 23), (39, 24), (40, 25),
                 (41, 26), (27, 42), (43, 28), (44, 29), (30, 45), (31, 46)]
        for month, expected in enumerate(pairs, 1):
            stamp = datetime(2026, month, 25, tzinfo=timezone(timedelta(hours=8))).timestamp()
            calendar = game.get_calendar_state(state, stamp)
            self.assertEqual(tuple(row["item_id"] for row in calendar["st_days"]), expected)
            calendar["st_days"] = [dict(calendar["st_days"][1], item_id=19 + month)]
            calendar["task_list"][1]["pro"] = 17
            pending = game.get_calendar_state(state, stamp)
            self.assertEqual([row["item_id"] for row in pending["st_days"]], [expected[1]])
            self.assertEqual(pending["task_list"][1]["pro"], 17)

    def test_november_solar_term_claim_and_month_rollover(self):
        class Socket:
            def __init__(self, *requests):
                self.requests = requests
                self.responses = {}

            async def __aiter__(self):
                for session, (command, data) in enumerate(self.requests, 1):
                    yield json.dumps({"cmd": command, "session": session, "data": data})

            async def send(self, message):
                message = json.loads(message)
                if "session" in message:
                    self.responses[message["session"]] = message["data"]

        china = timezone(timedelta(hours=8))
        for gallery in (False, True):
            state = new_state()
            with patch.object(game, "GALLERY_MODE", gallery), patch.object(game, "save_state"):
                stamp = datetime(2026, 11, 14, 0, 15, tzinfo=china).timestamp()
                with patch.object(game.time, "time", return_value=stamp):
                    claim = ("calendar.get_st_reward", {"day": 7, "month": "2026-11"})
                    socket = Socket(("calendar.load", {}), claim)
                    asyncio.run(game.serve_client(socket, state))
                    self.assertEqual(socket.responses[1]["st_days"], [{"day": 7, "item_id": 30}, {"day": 22, "item_id": 45}])
                    self.assertEqual(socket.responses[2]["offline_reason"], "tasks_incomplete")
                    game.calendar_record_clover_gain(state, 30)
                    game.calendar_complete_gacha_task(state)
                    socket = Socket(("calendar.get_st_reward", {"day": 22, "month": "2026-11"}), claim, claim)
                    asyncio.run(game.serve_client(socket, state))
                    self.assertEqual(socket.responses[1]["code"], 1)
                    self.assertEqual(socket.responses[2]["item_id"], 30)
                    self.assertEqual(socket.responses[3]["code"], 1)
                    self.assertEqual(game.get_calendar_state(state)["st_days"], [{"day": 22, "item_id": 45}])
                stamp = datetime(2026, 12, 1, 0, 15, tzinfo=china).timestamp()
                with patch.object(game.time, "time", return_value=stamp):
                    socket = Socket(("calendar.load", {}), claim)
                    asyncio.run(game.serve_client(socket, state))
                    self.assertEqual(socket.responses[1]["month"], "2026-12")
                    self.assertEqual(socket.responses[2]["offline_reason"], "month_changed")

    def test_gallery_flowerpots_preserve_selected_style_and_plants(self):
        state = new_state()
        data = game.get_flowerpot_data(state)
        plants = json.loads(json.dumps(data['plant_list']))
        with patch.object(game, 'GALLERY_MODE', True):
            self.assertEqual(game.get_flowerpot_data(state)['list'], [23001, 23002])
            data['show_index'] = 2
            game.get_flowerpot_data(state)
            self.assertEqual(data['show_index'], 2)
            self.assertEqual(data['plant_list'], plants)
        normal = new_state()
        self.assertEqual(game.get_flowerpot_data(normal)['list'], [23001])

    def test_cotton_tree_variants_share_background_offset(self):
        for rid in (1068, 1069, 1070, 1071):
            self.assertEqual(game._resource_xy_from_official(None, rid, 'test'), (0,-236))
        state = new_state()
        for rid in (1068,1069,1071):
            state['offline_meta']['album_full'] = {'12':{'id':12,'pic_id':205,'layers':[{'layer':[rid,0,0]}]}}
            self.assertEqual(game.album_picture_by_instance_id(state,12)['layers'][0]['layer'],[rid,0,-236])

    def test_vase_buds_bloom_and_lifetime(self):
        for flower, first, end in [(100, 2, 7), (1001, 3, 5), (10011, 5, 7)]:
            state = new_state()
            data = game.get_decoration_parts(state)
            data.update(put_id=flower, status=1, has_list=[{"id": flower, "num": 2}])
            state['offline_meta']['vase'] = {'decoration_id': flower, 'inserted_at': 100000}
            for day, expected in [(1, 1), (first, 2), (end-1, 2), (end, 0)]:
                game.advance_vase_decoration(state, 100000 + day*86400, save=False)
                self.assertEqual(data['status'], expected)
            self.assertEqual(data['has_list'][0]['num'], 1)
            game.advance_vase_decoration(state, 100000 + end*86400, save=False)
            self.assertEqual(data['has_list'][0]['num'], 1)

    def test_compost_uses_item_specific_absorption(self):
        policy = game.load_offline_policy()
        for item, duration in [(20001, 86400), (20004, 259200)]:
            state = new_state()
            game.sync_garden_meta_from_wire(state, 100000, policy)
            compost = game.get_compost_data(state)
            compost['box_list'] = [item, 0, 0, 0, 0, 0]
            game._compost_meta(state)['slots'] = {'1': {'item_id': item, 'placed_at': 100000}}
            game._advance_compost_fermentation(state, 100000+300+duration-1, policy)
            self.assertEqual(compost['box_list'][0], item)
            game._advance_compost_fermentation(state, 100000+300+duration, policy)
            self.assertEqual(compost['box_list'][0], 0)
            self.assertGreater(game.garden_meta(state)['fertility_bonus_points'], 0)

    def test_gallery_purchase_counts_toward_capsule_task(self):
        class Socket:
            def __init__(self): self.messages = []
            async def __aiter__(self):
                yield json.dumps({'cmd':'item.buy','session':1,'data':{'shop_id':0,'item_id':0,'price':10}})
                yield json.dumps({'cmd':'item.buy','session':2,'data':{'shop_id':0,'item_id':0,'price':10}})
            async def send(self, message): self.messages.append(json.loads(message))
        state = new_state()
        with patch.object(game, 'GALLERY_MODE', True), patch.object(game, 'save_state'):
            state['offline_meta']['gallery_edition'] = True
            game.get_role_parts(state)[2]['clover_point'] = 9999
            game.capsule_payload(state)
            state['offline_meta']['capsule'].update(task_list=[1],pre_coin=0,spend_clover=0)
            asyncio.run(game.serve_client(Socket(), state))
            self.assertEqual(state['offline_meta']['capsule']['pre_coin'], 1)
            self.assertEqual(game.get_role_parts(state)[2]['clover_point'], 9999)

    def test_gallery_trip_returns_and_survives_import(self):
        now = int(time.time())
        with patch.object(game, 'GALLERY_MODE', True), patch.object(game, 'save_state'):
            state = new_state()
            state['offline_meta']['gallery_edition'] = True
            game.get_role_parts(state)[2]['clover_point'] = 9999
            data, _, bag, _ = game.get_item_parts(state)
            bag[:] = [101, -1, -1, -1]
            data['bag_completed'] = True
            state['offline_meta']['travel_ready_armed_at'] = now
            game.schedule_normal_departure(state, now)
            self.assertTrue(game.advance_activity_state(state, now+game.DEPART_DELAY_SECONDS))
            due = state['offline_meta']['activity']['plan']['return_at']
            with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]/'.build') as folder:
                root = Path(folder)
                source, backup = root/'gallery_state.json', root/'gallery.frogsave'
                game.atomic_write_json(source, state)
                export_save(source, backup, 'gallery')
                restored = json.loads(import_save(backup, root/'restored', 'gallery').read_text(encoding='utf8'))
            self.assertIsNone(game.settle_due_travel_return(restored, due-1))
            self.assertIsNotNone(game.settle_due_travel_return(restored, due))
            self.assertEqual(game.get_role_parts(restored)[1]['status'], game.FROG_HOME)
            self.assertIsNone(game.settle_due_travel_return(restored, due))
            data, _, bag, _ = game.get_item_parts(restored)
            bag[:] = [101, -1, -1, -1]
            data['bag_completed'] = True
            restored['offline_meta']['travel_ready_armed_at'] = due
            game.schedule_normal_departure(restored, due)
            self.assertTrue(game.advance_activity_state(restored, due+game.DEPART_DELAY_SECONDS))

    def test_roof_branch_and_shadow(self):
        layers = game.build_picture_layers(game.picture_by_id(101))
        positions = {row['layer'][0]: row['layer'][1:] for row in layers}
        self.assertEqual(positions[12], [73, 0])
        self.assertEqual(positions[10], [282, 280])
        state = new_state()
        state['offline_meta']['album_full'] = {'77': {'id':77,'pic_id':101,'layers':[
            {'layer':[12,0,0]}, {'layer':[10,0,0]}]}}
        repaired = game.album_picture_by_instance_id(state, 77)
        self.assertEqual(repaired['layers'][0]['layer'], [12,73,0])
        self.assertEqual(state['offline_meta']['album_full']['77']['layers'][0]['layer'], [12,0,0])


if __name__ == '__main__': unittest.main()
