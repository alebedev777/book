import io
import os
import re
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlencode

from app.config import get_settings
from app.db import SyncSession
from app.generation.llm.llm_json import model_for_prompt
from app.generation.llm.model_profile import models_for, use_models
from app.models import Character, CharacterLook, LookStatus, Order, OrderStatus, Subscription, User
from app.generation.render.pdf_builder import build_pdf
from app.characters.portraits import prepare
from app.commerce.store import first_date, next_free, prices
from app.generation.images.vision import _vision_models
from app.worker.demo_book import demo_image, demo_story
from app.errors import AppError
from fastapi.testclient import TestClient
from sqlalchemy import select


class FamilyRules(unittest.TestCase):
    def test_calendar_and_lead(self):
        now = datetime(2028, 1, 31, 16, tzinfo=UTC)
        with patch.multiple(get_settings(), free_book_interval="P1M", subscription_lead_minutes=90):
            self.assertEqual(next_free(now), datetime(2028, 2, 29, 16, tzinfo=UTC))
            self.assertEqual(first_date("Europe/Moscow", "19:00", now), now + timedelta(days=1))
        with patch.object(get_settings(), "free_book_interval", "P14D"):
            self.assertEqual(next_free(now), now + timedelta(days=14))

    def test_no_silent_fallback(self):
        with patch.multiple(
            get_settings(),
            mini_text_model="small",
            mini_fast_model="cheap",
            mini_vision_model="eyes",
            full_text_model="large",
        ):
            with use_models(models_for(True)):
                self.assertEqual(model_for_prompt("story"), "small")
                self.assertEqual(model_for_prompt("review"), "cheap")
                self.assertEqual(_vision_models(), ["eyes"])
                with use_models(models_for(False)):
                    self.assertEqual(model_for_prompt("story"), "large")
                self.assertEqual(model_for_prompt("story"), "small")

    def test_actual_image_transport_routes_roles(self):
        from app.generation.images.transport import request_image

        with (
            patch.multiple(
                get_settings(),
                openai_base_url="https://test.invalid",
                full_image_model="paint",
                full_panorama_model="wide",
                full_portrait_model="faces",
                mini_image_model="basic",
            ),
            patch("app.generation.images.transport.httpx.post") as post,
        ):
            post.return_value.json.return_value = {"data": [{"b64_json": "YWJj"}]}
            with use_models(models_for(False)):
                for stage in ("image", "portrait", "panorama"):
                    self.assertEqual(request_image("scene", references=[], stage=stage), b"abc")
            with use_models(models_for(True)):
                request_image("scene", references=[], stage="portrait")
            self.assertEqual(
                [call.kwargs["json"]["model"] for call in post.call_args_list],
                ["paint", "faces", "wide", "basic"],
            )

    def test_unavailable_price_and_disabled_stub(self):
        with patch.multiple(
            get_settings(),
            payments_enabled=True,
            payments_stub=True,
            single_book_price_rub="1.009",
            subscription_month_price_rub="17.95",
        ):
            with self.assertLogs(level="ERROR"):
                items = prices()
            self.assertNotIn("single", items)
            self.assertEqual(items["subscription"], 1795)
            with patch.object(get_settings(), "payments_stub", False):
                self.assertEqual(prices(), {})

    def test_old_choice_cannot_be_applied_to_new_variants(self):
        child = SimpleNamespace(portraits={"hero:ink": {"images": ["a", "b"], "version": "2"}})
        with self.assertRaises(AppError):
            prepare(child, "hero:ink", "grant", "choose", 1, "", "1")

    def test_print_and_mobile_spreads(self):
        layout = dict(
            book=demo_story("Лена", 10),
            cover_image=demo_image(0),
            page_images=[demo_image(i) for i in range(10)],
            panoramas={i: demo_image(-i) for i in (4, 8)},
        )
        screen, paper = build_pdf(**layout), build_pdf(**layout, printing=True)
        self.assertEqual(len(re.findall(rb"/Type /Page\b", screen)), 13)
        self.assertEqual(len(re.findall(rb"/Type /Page\b", paper)), 16)
        try:
            from pypdf import PdfReader
        except ImportError:
            return
        mobile = PdfReader(io.BytesIO(screen))
        self.assertEqual(
            [i for i, p in enumerate(mobile.pages, 1) if p.mediabox.width > p.mediabox.height], [6, 11]
        )
        pages = PdfReader(io.BytesIO(paper)).pages
        self.assertEqual([i for i, p in enumerate(pages, 1) if not p.extract_text()], [6, 7, 12, 13])
        for i in (5, 11):
            self.assertEqual(pages[i].images[0].data, pages[i + 1].images[0].data)
            self.assertNotEqual(pages[i].get_contents().get_data(), pages[i + 1].get_contents().get_data())


@unittest.skipUnless(os.getenv("PILOT_TEST_DB") == "isolated", "requires disposable PostgreSQL")
class FamilyJourney(unittest.TestCase):
    def setUp(self):
        from app.migrate import upgrade_schema
        from app.main import app

        upgrade_schema()

        self.uid = uuid.uuid4().int % 10**12
        self.auth = urlencode({"user": '{"id":%s}' % self.uid, "hash": "dev-local-preview"})
        self.assets = {}
        self.enterContext(
            patch.multiple(
                get_settings(),
                bot_token="",
                openai_api_key="",
                payments_enabled=True,
                payments_stub=True,
                book_video_enabled=True,
                routerai_api_key="fake",
                subscription_month_price_rub="3000",
                second_hero_discount_percent=50,
                single_book_price_rub="300",
                video_pack_5_price_rub="410.05",
            )
        )
        for module in (
            "orders.context",
            "orders.submit",
            "worker.pictures",
            "worker.pipeline",
            "worker.portraits",
            "characters.portraits",
            "characters.service",
            "routers.characters",
            "routers.child_context",
        ):
            self.enterContext(
                patch(
                    f"app.{module}.upload_bytes",
                    side_effect=lambda data, key, mime: self.assets.update({key: data}),
                )
            )
        for module in ("orders.context", "characters.portraits", "routers.extras"):
            self.enterContext(patch(f"app.{module}.download_bytes", side_effect=self.assets.__getitem__))
        for name in (
            "app.main.ensure_bucket",
            "app.worker.pipeline.celery_app.send_task",
            "app.orders.submit.generate_book_task.apply_async",
            "app.worker.pipeline.record_insight",
        ):
            self.enterContext(patch(name))
        self.client = self.enterContext(TestClient(app))
        from app.db import engine, sync_engine

        self.addCleanup(sync_engine.dispose)
        self.addCleanup(self.client.portal.call, engine.dispose)
        self.a, self.b = self.child("Мира"), self.child("Алла")

    def child(self, name):
        response = self.client.post(
            "/api/characters",
            data=dict(init_data=self.auth, child_name=name, child_age=5, consent=True),
            files={"photo": ("photo.jpg", demo_image(1), "image/jpeg")},
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["id"]

    def post(self, url, expected=200, **fields):
        response = self.client.post("/api/" + url, data=dict(init_data=self.auth, **fields))
        self.assertEqual(response.status_code, expected, response.text)
        return response.json()

    def buy(self, product, heroes=()):
        offer = self.post("offers", product=product, heroes=list(heroes))
        path = f"offers/{offer['id']}/buy"
        state = self.post(path)
        self.assertEqual(state, self.post(path))
        return offer, state

    def setup_open(self, hero):
        me = self.client.get("/api/me", params={"init_data": self.auth})
        self.assertEqual(me.status_code, 200, me.text)
        return next(child["family_setup_open"] for child in me.json()["characters"] if child["id"] == hero)

    def test_pack_counts_orders_and_refunds_per_hero(self):
        from app.commerce.billing import refund_order_book
        from app.commerce.store import account

        with patch.multiple(get_settings(), book_pack_3_price_rub="799", book_pack_5_price_rub="", book_pack_10_price_rub=""):
            self.assertEqual(prices()["book_5"], 150000)
            self.assertEqual(prices()["book_10"], 300000)
            self.post("offers", 409, product="book_2", heroes=[self.a])
            self.post("offers", 422, product="book_3", heroes=[self.a, self.b])
            offer, state = self.buy("book_3", [self.a])
            self.assertEqual(offer["amount"], 79900)
            self.assertEqual(state["book_counts"], {self.a: 3})
            self.assertTrue(self.setup_open(self.a))
        self.post("orders", 409, source="single", character_id=self.b, request_id=uuid.uuid4())
        data = dict(source="single", character_id=self.a, door_id="peers", theme_id="pretend-play", style_id="anime")
        for remaining in (2, 1, 0):
            data["request_id"] = uuid.uuid4()
            result = self.post("orders", **data)
            self.assertEqual(result, self.post("orders", **data))
            self.assertEqual(self.setup_open(self.a), remaining > 0)
            with SyncSession() as db:
                counts = account(db, db.get(User, self.uid))["book_counts"]
                self.assertEqual(counts.get(self.a, 0), remaining)
                if remaining:
                    from app.worker.pipeline import run_book_pipeline
                    run_book_pipeline(db.get(Order, uuid.UUID(result["id"])), db)
        self.post("orders", 409, **dict(data, request_id=uuid.uuid4()))
        with SyncSession() as db:
            order = db.get(Order, uuid.UUID(result["id"]))
            self.assertTrue(refund_order_book(db, order))
            db.commit()
            self.assertFalse(refund_order_book(db, order))
            user = db.get(User, self.uid)
            self.assertEqual(account(db, user)["book_counts"], {self.a: 1})
            self.assertEqual(user.books_balance, 0)
            self.assertTrue(user.gift_available)
        self.assertTrue(self.setup_open(self.a))

    def test_month_for_two_heroes(self):
        from app.worker.schedule import reserve_issue

        offer, store = self.buy("subscription", [self.a, self.b])
        self.assertEqual(offer["amount"], 450000)
        self.assertEqual(len(store["subscriptions"]), 2)
        self.assertTrue(self.setup_open(self.a))
        self.assertTrue(self.setup_open(self.b))
        for period in store["subscriptions"]:
            self.assertIsNone(period["next_at"])
            self.post(
                "subscriptions/" + period["id"], zone="Europe/Moscow", clock="19:00", style="watercolor"
            )
        self.post("offers", 409, product="subscription", heroes=[self.a])
        with SyncSession() as db:
            periods = list(db.scalars(select(Subscription).where(Subscription.telegram_user_id == self.uid)))
            dates = set()
            for _ in range(30):
                for period in periods:
                    cutoff = period.next_at
                    order = reserve_issue(db, period.id, cutoff)
                    dates.add((order.character_id, order.deliver_at))
                    self.assertIsNone(reserve_issue(db, period.id, cutoff))
            self.assertEqual(len(dates), 60)
            self.assertEqual([p.remaining for p in periods], [0, 0])
            self.assertEqual(db.get(User, self.uid).amount_paid_minor, 0)
        self.assertFalse(self.setup_open(self.a))
        self.assertFalse(self.setup_open(self.b))

    def test_partial_month_and_price_change(self):
        _, store = self.buy("subscription", [self.a])
        period = uuid.UUID(store["subscriptions"][0]["id"])
        with SyncSession() as db:
            p = db.get(Subscription, period)
            p.remaining, p.next_at = 20, first_date(p.timezone, p.local_time)
            db.commit()
        offer = self.post("offers", product="subscription", heroes=[self.b])
        self.assertEqual(offer["amount"], 100000)
        with patch.object(get_settings(), "second_hero_discount_percent", 0):
            self.post(f"offers/{offer['id']}/buy", 409)

    def test_free_single_video_and_print(self):
        from app.worker.pipeline import run_book_pipeline
        from app.worker.video import settle

        self.buy("single", [self.a])
        self.post("orders", 409, source="single", character_id=self.b, request_id=uuid.uuid4())
        ids = []
        for source in ("single", "free"):
            data = dict(
                source=source,
                request_id=str(uuid.uuid4()),
                character_id=self.a,
                theme_id="pretend-play",
                door_id="peers",
                style_id="anime",
                story_problem="Мира строит город из коробок.",
                story_register="wonder",
            )
            result = self.post("orders", **data)
            self.assertEqual(result, self.post("orders", **data))
            ids.append(result["id"])
            with SyncSession() as db:
                order = db.get(Order, uuid.UUID(result["id"]))
                self.assertEqual(order.is_gift, source == "free")
                self.assertEqual(order.style_id, "anime")
                self.assertEqual((order.door_id, order.theme_id), ("peers", "pretend-play"))
                self.assertEqual(order.story_problem, data["story_problem"])
                self.assertEqual(order.story_register, "wonder")
                self.assertEqual(order.model_profile, models_for(order.is_gift))
                run_book_pipeline(order, db)
                self.assertEqual(order.page_count, 4 if order.is_gift else 14)
                self.assertIn(order.print_key, self.assets)
                look = db.scalar(
                    select(CharacterLook).where(
                        CharacterLook.character_id == order.character_id,
                        CharacterLook.style_id == order.style_id,
                    )
                )
                self.assertIsNotNone(look)
                self.assertEqual(look.status, LookStatus.ready)
                self.assertTrue(look.image_key)
                self.assertEqual(db.get(User, self.uid).gift_available, source == "single")
        self.post("orders", 409, source="free", request_id=uuid.uuid4(), character_id=self.b)
        self.post("videos", 409, books=ids)
        _, store = self.buy("video_5")
        self.assertEqual(store["video_balance"], 5)
        with patch("app.routers.extras.enqueue_video") as queue:
            self.assertEqual(self.post("videos", books=ids + ids)["balance"], 3)
            self.assertEqual(self.post("videos", books=ids)["balance"], 3)
            self.assertEqual(queue.await_count, 2)
        for _ in range(2):
            settle(uuid.UUID(ids[0]), self.uid, True)
            settle(uuid.UUID(ids[1]), self.uid, False)
        with SyncSession() as db:
            self.assertEqual(db.get(User, self.uid).video_balance, 4)
        with (
            patch("app.routers.extras.send_to_topic", return_value=True) as send,
            patch("app.routers.extras.send_file_to_topic", return_value=True) as send_pdf,
        ):
            for _ in range(2):
                self.post(f"orders/{ids[1]}/print", copies=2, city="Москва", binding="Мягкий")
            send.assert_awaited_once()
            self.assertNotIn("photo", str(send.await_args.args[3]))
            send_pdf.assert_awaited_once()
            self.assertEqual(send_pdf.await_args.kwargs["method"], "sendDocument")
            self.assertEqual(send_pdf.await_args.kwargs["mime"], "application/pdf")

    def test_portrait_choices_snapshot(self):
        from app.characters.portraits import render_choices

        self.buy("single", [self.a])
        url = f"characters/{self.a}/portraits"
        self.post(url, 403, action="generate", style="anime")
        self.buy("subscription", [self.a])
        with (
            patch("app.routers.portraits.portrait_task.apply_async") as queue,
            patch("app.characters.portraits.request_image", side_effect=[b"one", b"two", b"three", b"fixed"]) as image,
        ):
            row = self.post(url, action="generate", style="anime")
            for action in ("generate", "edit"):
                args = queue.call_args.kwargs["args"]
                render_choices(uuid.UUID(args[0]), *args[1:])
                row = self.post(url, action="read", style="anime")
                if action == "generate":
                    self.assertEqual(len(row["images"]), 3)
                    self.post(
                        url,
                        action="edit",
                        index=1,
                        note="Чёлку короче",
                        style="anime",
                        version=row["version"],
                    )
            self.assertEqual(row["remaining"], 1)
            self.assertEqual(image.call_args.kwargs["references"][1], b"two")
            self.post(url, action="choose", index=3, style="anime", version=row["version"])
        result = self.post(
            "orders",
            source="single",
            request_id=uuid.uuid4(),
            character_id=self.a,
            theme_id="pretend-play",
            door_id="peers",
            style_id="anime",
        )
        self.assertEqual(self.assets[f"orders/{result['id']}/photo.jpg"], b"fixed")

    def test_account_lock_under_concurrent_children_and_payments(self):
        offer = self.post("offers", product="video_5")
        with ThreadPoolExecutor(max_workers=2) as pool:
            states = list(pool.map(lambda _: self.post(f"offers/{offer['id']}/buy"), range(2)))
            self.assertEqual([s["video_balance"] for s in states], [5, 5])

            def attempt(hero):
                return self.client.post(
                    "/api/orders",
                    data=dict(
                        init_data=self.auth,
                        character_id=hero,
                        source="free",
                        request_id=str(uuid.uuid4()),
                        style_id="anime",
                        door_id="own",
                        custom_theme="Построим маяк для маленьких корабликов",
                    ),
                ).status_code

            results = list(pool.map(attempt, (self.a, self.b)))
        self.assertEqual(sorted(results), [200, 409])
        with SyncSession() as db:
            order = db.scalars(select(Order).where(Order.telegram_user_id == self.uid)).one()
            self.assertEqual(order.custom_theme, "Построим маяк для маленьких корабликов")
            self.assertEqual(order.story_problem, order.custom_theme)
            self.assertEqual(order.style_id, "anime")
            self.assertEqual(order.model_profile["text"], get_settings().mini_text_model)
            self.assertFalse(order.child_context["people"])

    def test_free_hero_locked_until_paid_setup_window(self):
        url = f"/api/characters/{self.a}"
        changes = dict(init_data=self.auth, child_name="Лена", child_age=7, consent=True)
        self.buy("subscription", [self.b])
        self.buy("video_1")
        for files in (None, {"photo": ("new.jpg", demo_image(2), "image/jpeg")}):
            self.assertEqual(self.client.patch(url, data=changes, files=files).status_code, 403)
        self.post(f"characters/{self.a}/portraits", 403, action="generate", style="anime")
        result = self.client.patch(url + "/context", data={
            "init_data": self.auth, "payload": '{"profile":{"interests":["Маяки"]}}',
        })
        self.assertEqual(result.status_code, 200)
        self.assertEqual((result.json()["name"], result.json()["age"]), ("Мира", 5))
        person = str(uuid.uuid4())
        self.assertEqual(self.client.put(url + "/people/" + person, data={
            "init_data": self.auth, "payload": '{"name":"Лиза","role":"Мама","in_stories":true}',
        }).status_code, 403)
        self.post("orders", 400, source="free", request_id=uuid.uuid4(), character_id=self.a,
                  door_id="peers", theme_id="pretend-play", style_id="invalid")
        result = self.post("orders", source="free", request_id=uuid.uuid4(), character_id=self.a,
                           door_id="peers", theme_id="pretend-play", style_id="anime")
        with SyncSession() as db:
            order = db.get(Order, uuid.UUID(result["id"]))
            self.assertEqual(order.child_context["profile"]["interests"], ["Маяки"])
            self.assertEqual(order.child_context["people"], [])
            order.status = OrderStatus.done
            db.commit()
        self.buy("single", [self.a])
        result = self.client.put(url + "/people/" + person, data={
            "init_data": self.auth, "payload": '{"name":"Лиза","role":"Мама","in_stories":true}',
        })
        self.assertEqual(result.status_code, 200)
        self.assertTrue(result.json()["family_setup_open"])
        for child in (self.a, self.b):
            result = self.client.patch(f"/api/characters/{child}", data=changes)
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json()["name"], "Лена")
        self.post("orders", source="single", character_id=self.a, request_id=uuid.uuid4(),
                  door_id="peers", theme_id="pretend-play", style_id="anime")
        self.assertEqual(self.client.patch(url, data=changes).status_code, 403)
        self.assertEqual(self.client.put(url + "/people/" + str(uuid.uuid4()), data={
            "init_data": self.auth, "payload": '{"name":"Папа","role":"Папа","in_stories":true}',
        }).status_code, 403)

    def test_free_uses_original_photos_even_for_subscriber(self):
        with SyncSession() as db:
            child = db.get(Character, uuid.UUID(self.a))
            child.context = {"people": [
                {"id": "mum", "name": "Анна", "role": "Мама", "in_stories": True, "photo_key": "raw"},
                {"id": "other", "in_stories": False, "photo_key": "hidden"},
            ]}
            child.portraits = {f"{target}:anime": {"selected": "paid"} for target in ("hero", "mum")}
            original = self.assets[child.photo_key]
            db.commit()
        self.assets["raw"] = b"family photo"
        self.buy("subscription", [self.a])
        result = self.post("orders", source="free", request_id=uuid.uuid4(), character_id=self.a,
                           door_id="own", custom_theme="Про маму и кораблик", style_id="anime")
        with SyncSession() as db:
            order = db.get(Order, uuid.UUID(result["id"]))
            self.assertEqual(self.assets[order.photo_key], original)
            self.assertFalse(order.child_context["approved"])
            (mum,) = order.child_context["people"]
            self.assertFalse(mum["approved"])
            self.assertEqual(self.assets[mum["photo_key"]], b"family photo")

    def test_family_permissions_and_frozen_portrait(self):
        from app.orders.service import ensure_consent
        from app.characters.portraits import clear_portraits

        person = str(uuid.uuid4())
        self.buy("subscription", [self.a])
        with SyncSession() as db:
            child = db.get(Character, uuid.UUID(self.a))
            child.context = {
                "people": [
                    {"id": person, "in_stories": True, "name": "Аня", "role": "Мама", "photo_key": "mom"},
                    {
                        "id": "blocked",
                        "in_stories": False,
                        "name": "Борис",
                        "role": "Друг",
                        "photo_key": "no",
                    },
                ]
            }
            child.portraits = {f"{person}:anime": {"images": ["chosen"], "selected": "chosen"}}
            db.commit()
        self.assets["chosen"] = b"approved"
        self.post(f"characters/{self.a}/portraits", 409, action="read", target="blocked", style="anime")
        self.post(f"characters/{self.b}/portraits", 403, action="read", target=person, style="anime")
        self.buy("single", [self.a])
        data = self.post(
            "orders",
            source="single",
            request_id=uuid.uuid4(),
            character_id=self.a,
            theme_id="pretend-play",
            door_id="peers",
            style_id="anime",
        )
        with SyncSession() as db:
            order = db.get(Order, uuid.UUID(data["id"]))
            people = order.child_context["people"]
            self.assertEqual([p["id"] for p in people], [person])
            self.assertTrue(people[0]["approved"])
            self.assertEqual(self.assets[people[0]["photo_key"]], b"approved")
            ensure_consent(db, order)
            child = db.get(Character, uuid.UUID(self.a))
            self.assertEqual(clear_portraits(child, person), ["chosen"])
            child.context = {}
            db.commit()
            with self.assertRaisesRegex(ValueError, "person_changed"):
                ensure_consent(db, order)

    def test_issue_is_hidden_before_delivery_and_released_after_timeout(self):
        from app.models import OrderStatus
        from app.worker.schedule import release_abandoned, reserve_issue

        _, data = self.buy("subscription", [self.a])
        sid = data["subscriptions"][0]["id"]
        self.post("subscriptions/" + sid, style="anime", zone="Europe/Moscow", clock="19:00", send=False)
        with SyncSession() as db:
            period = db.get(Subscription, uuid.UUID(sid))
            issue = reserve_issue(db, period.id, period.next_at)
            self.assertFalse(issue.child_context["send_to_chat"])
            self.assertTrue(db.get(Character, uuid.UUID(self.a)).family_setup_open)
            issue.status = OrderStatus.done
            issue.pdf_key = "prepared.pdf"
            db.commit()
            self.assertEqual(self.client.get("/api/books", params={"init_data": self.auth}).json(), [])
            self.post(f"orders/{issue.id}/send", 404)
            self.post("videos", 404, books=[str(issue.id)])
            issue.status = OrderStatus.generating_images
            issue.updated_at = datetime.now(UTC) - timedelta(hours=3)
            db.commit()
            release_abandoned(db, datetime.now(UTC))
            self.assertEqual(issue.status, OrderStatus.failed)
            self.post(f"subscriptions/retry/{issue.id}")
            db.refresh(issue)
            self.assertEqual(issue.status, OrderStatus.pending)
            self.assertEqual(period.remaining, 29)

    def test_balance_is_independent_and_failure_refunds_only_once(self):
        from app.commerce.billing import refund_order_book
        from app.models import OrderStatus

        with SyncSession() as db:
            user = db.get(User, self.uid)
            user.books_balance = 2
            db.commit()
            result = self.post(
                "orders",
                source="balance",
                request_id=uuid.uuid4(),
                character_id=self.a,
                door_id="peers",
                theme_id="pretend-play",
            )
            db.refresh(user)
            self.assertTrue(user.gift_available)
            self.assertEqual(user.books_balance, 1)
            self.assertFalse(self.setup_open(self.a))
            order = db.get(Order, uuid.UUID(result["id"]))
            order.status = OrderStatus.failed
            self.assertTrue(refund_order_book(db, order))
            db.commit()
            self.assertFalse(refund_order_book(db, order))
            self.assertEqual(user.books_balance, 2)
