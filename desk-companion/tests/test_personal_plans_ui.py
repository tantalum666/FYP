"""Daily chat, responsive layouts and durable follow-through. All user data is synthetic."""

import os
from pathlib import Path

import pytest
from test_personal_plans import PROJECT
from test_trip_planning_ui import trip_page  # noqa: F401


def shot(page, name):
    if folder := os.environ.get("DESK_TEST_EVIDENCE"):
        path = Path(folder)
        path.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=path / (name + ".png"))


@pytest.fixture
def desk(trip_page):  # noqa: F811
    from playwright.sync_api import expect

    page = trip_page
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("console", lambda s: errors.append(s.text) if s.type == "error" else None)
    box = page.get_by_role("textbox", name="向助理发送消息")
    expect(box).to_be_visible()
    assert page.title() and "page=assistant" in page.url

    def ask(words):
        box.fill(words)
        page.get_by_role("button", name="发送消息", exact=True).click()
        expect(box).to_have_value("")
        expect(page.get_by_text(words, exact=True).last).to_be_visible()

    yield page, ask, page.locator(".agenda-plan:visible")
    assert not page.locator("vite-error-overlay").count()
    assert not errors


def test_project_and_preference_in_conversation(desk):
    from playwright.sync_api import expect

    page, ask, card = desk
    ask(PROJECT)
    expect(card).to_contain_text("桌面与 Google")
    expect(card.locator(".agenda-blocks li")).to_have_count(3)
    for width in [1190, 390, 320]:
        page.set_viewport_size(dict(width=width, height=844))
        assert card.evaluate("el=>el.scrollWidth<=el.clientWidth+1")
        shot(page, "project-" + str(width))
    page.set_viewport_size(dict(width=390, height=844))
    card.get_by_role("button", name="保存日程和清单").click()
    expect(card).to_contain_text("已保存")
    step = card.locator(".agenda-steps input").first
    step.click()
    expect(step).to_be_checked()
    card.get_by_role("button", name="重新试排").click()
    card.get_by_role("button", name="确认更新安排").click()
    expect(step).to_be_checked()
    shot(page, "project-saved")
    page.reload(wait_until="domcontentloaded")
    expect(card).to_contain_text("已保存")
    expect(step).to_be_checked()
    ask("以后买T恤默认白色XL")
    expect(card).to_contain_text("White")
    card.get_by_role("button", name="保存偏好").click()
    expect(page.get_by_text("偏好已保存", exact=False).last).to_be_visible()
    ask("我的安排")
    expect(card).to_contain_text("项目演示")
    expect(step).to_be_checked()
    card.get_by_role("button", name="撤回安排").click()
    card.get_by_role("button", name="确认撤回").click()
    expect(page.locator(".agenda-success").last).to_contain_text("已撤回")


def test_track_trip_from_selection_then_return_and_reprice(desk):
    from playwright.sync_api import expect

    page, ask, card = desk
    ask("我想去东京玩")
    trip = page.locator(".trip-plan:visible")
    trip.get_by_role("button", name="选第 1 套").click()
    trip.get_by_role("button", name="行前准备与跟进").click()
    expect(card).to_contain_text("沙盒试算")
    expect(card).to_contain_text("每 30 分钟")
    shot(page, "watch-review")
    page.set_viewport_size(dict(width=390, height=844))
    assert card.evaluate("el=>el.scrollWidth<=el.clientWidth+1")
    card.locator(".agenda-materials summary").click()
    expect(card.locator(".agenda-note-copy")).to_contain_text("机场当地时间")
    card.locator(".agenda-materials summary").click()
    card.get_by_text("登录自然到期后继续检查", exact=False).click()
    expect(card).to_contain_text("每 3 小时")
    card.get_by_role("button", name="保存日程和清单").click()
    expect(card).to_contain_text("已保存")
    card.get_by_role("button", name="立即检查").click()
    expect(card).to_contain_text("已核对报价")
    shot(page, "watch-checked")
    page.reload(wait_until="domcontentloaded")
    expect(card).to_contain_text("已核对报价")
    ask("下周五晚上七点和朋友聚餐")
    expect(card).to_contain_text("聚餐")
    card.locator(".agenda-materials summary").click()
    expect(card.locator(".agenda-note-copy")).to_contain_text("忌口")
    expect(page.get_by_role("button", name="立即检查")).to_have_count(0)
    ask("我的安排")
    expect(card).to_contain_text("东京行程")
    card.get_by_role("button", name="停止跟进").click()
    expect(card).to_contain_text("未自动核对")
    card.get_by_role("button", name="重新查价").click()
    expect(trip.get_by_role("button", name="查看航班")).to_be_visible()
    expect(page.get_by_text("与保存时同价。", exact=False).last).to_be_visible()
