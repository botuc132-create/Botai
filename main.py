import asyncio
import logging
import os
import shutil
import tempfile
import uuid
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, FSInputFile
from aiogram.enums import ChatAction
from aiogram.exceptions import TelegramBadRequest

from config import settings
from agent import run_agent_task
from workspace import prepare_workspace, make_result_archive, find_apks, cleanup_workspace

logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO),
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("filedevbot")
bot = Bot(settings.bot_token)
dp = Dispatcher()
semaphore = asyncio.Semaphore(settings.max_parallel_jobs)
active_jobs: dict[int, str] = {}

WELCOME = (
    "Xin chào! Đây là AI File Developer Bot.\n\n"
    "Gửi file hoặc ZIP dự án kèm yêu cầu, ví dụ:\n"
    "• Sửa giao diện đăng nhập thành nền tối\n"
    "• Tìm và sửa lỗi trong project Python\n"
    "• Cập nhật website và đóng gói lại source\n"
    "• Build APK nếu dự án Android có Gradle wrapper và môi trường Android phù hợp\n\n"
    "Lệnh: /help, /status, /cancel"
)


def authorized(user_id: int) -> bool:
    # Fail closed: no one can run jobs until ADMIN_IDS is configured.
    return user_id in settings.admin_ids


async def deny(message: Message):
    await message.answer("Bot chưa được cấp quyền cho tài khoản này. Admin cần cấu hình ADMIN_IDS trên Railway.")


@dp.message(CommandStart())
async def start(message: Message):
    if not authorized(message.from_user.id):
        return await deny(message)
    await message.answer(WELCOME)


@dp.message(Command("help"))
async def help_cmd(message: Message):
    if not authorized(message.from_user.id):
        return await deny(message)
    await message.answer(WELCOME)


@dp.message(Command("status"))
async def status(message: Message):
    if not authorized(message.from_user.id):
        return await deny(message)
    job = active_jobs.get(message.from_user.id)
    await message.answer(f"Công việc hiện tại: {job}" if job else "Bạn hiện không có công việc đang chạy.")


@dp.message(Command("cancel"))
async def cancel(message: Message):
    if not authorized(message.from_user.id):
        return await deny(message)
    await message.answer("Bản khởi tạo hiện chưa hỗ trợ dừng tiến trình Claude đang chạy. Hãy chờ tác vụ kết thúc.")


async def process_request(message: Message, file_path: Path | None, user_prompt: str):
    user_id = message.from_user.id
    if not authorized(user_id):
        return await deny(message)
    if user_id in active_jobs:
        return await message.answer("Bạn đang có một tác vụ chạy. Hãy đợi tác vụ đó hoàn thành rồi gửi yêu cầu tiếp theo.")
    if not user_prompt.strip():
        return await message.answer("Hãy ghi rõ bạn muốn sửa hoặc tạo gì. Ví dụ: 'Sửa giao diện trang đăng nhập thành màu tối'.")

    job_id = uuid.uuid4().hex[:8]
    active_jobs[user_id] = job_id
    status_msg = await message.answer(f"🛠 Đã nhận yêu cầu #{job_id}. Đang chuẩn bị dự án...")
    workspace = None
    try:
        async with semaphore:
            workspace = await asyncio.to_thread(prepare_workspace, file_path, settings.work_dir, job_id)
            await bot.send_chat_action(message.chat.id, ChatAction.TYPING)
            await status_msg.edit_text(f"🧠 Đang phân tích và chỉnh sửa dự án #{job_id}. Quá trình có thể mất vài phút...")
            result_text = await run_agent_task(workspace, user_prompt)
            await status_msg.edit_text(f"📦 Đã xử lý xong yêu cầu #{job_id}. Đang đóng gói kết quả...")
            archive = await asyncio.to_thread(make_result_archive, workspace, settings.output_dir, job_id)
            await message.answer_document(FSInputFile(archive), caption=f"✅ Kết quả #{job_id}\n{result_text[:700]}")
            apks = await asyncio.to_thread(find_apks, workspace)
            for apk in apks[:3]:
                await message.answer_document(FSInputFile(apk), caption=f"📱 APK build được: {apk.name}")
            await status_msg.delete()
    except Exception as exc:
        log.exception("Job %s failed", job_id)
        safe_error = str(exc).replace(settings.anthropic_api_key or "__none__", "[HIDDEN]")
        await message.answer(f"❌ Tác vụ #{job_id} chưa hoàn thành.\nLỗi: {safe_error[:900]}\n\nFile gốc của bạn không bị ghi đè; hãy gửi lại yêu cầu sau khi khắc phục lỗi.")
    finally:
        active_jobs.pop(user_id, None)
        if workspace and settings.cleanup_workspaces:
            await asyncio.to_thread(cleanup_workspace, workspace)


@dp.message(F.document)
async def handle_document(message: Message):
    if not authorized(message.from_user.id):
        return await deny(message)
    doc = message.document
    if doc.file_size and doc.file_size > settings.max_upload_mb * 1024 * 1024:
        return await message.answer(f"File vượt giới hạn hiện tại ({settings.max_upload_mb} MB). Telegram Bot API cloud có giới hạn tải file; muốn nhận file lớn hơn cần thiết kế thêm local Bot API server hoặc kho lưu trữ riêng.")
    suffix = Path(doc.file_name or "upload.bin").suffix.lower()
    if suffix not in settings.allowed_extensions and suffix not in {".zip", ".tar", ".gz", ".tgz", ".apk", ".aab"}:
        return await message.answer("Định dạng này chưa nằm trong danh sách nhận ở bản khởi tạo. Bạn có thể gửi ZIP chứa dự án.")
    tmp_dir = Path(tempfile.mkdtemp(prefix="filedev-upload-"))
    target = tmp_dir / Path(doc.file_name or "upload.bin").name
    try:
        tg_file = await bot.get_file(doc.file_id)
        await bot.download_file(tg_file.file_path, destination=target)
        prompt = message.caption or "Hãy phân tích dự án, mô tả cấu trúc và đề xuất các lỗi rõ ràng. Không thay đổi file nếu người dùng chưa yêu cầu chỉnh sửa cụ thể."
        await process_request(message, target, prompt)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


@dp.message(F.text & ~F.text.startswith("/"))
async def handle_text(message: Message):
    if not authorized(message.from_user.id):
        return await deny(message)
    await process_request(message, None, message.text or "")


async def main():
    if not settings.admin_ids:
        raise RuntimeError("ADMIN_IDS is empty. Set your Telegram numeric user ID in Railway Variables.")
    Path(settings.work_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.output_dir).mkdir(parents=True, exist_ok=True)
    log.info("Starting Telegram AI File Developer Bot")
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    asyncio.run(main())
