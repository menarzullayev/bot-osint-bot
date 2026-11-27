import asyncio
from pyrogram import Client

class MasterDumper:
    def __init__(self, client: Client, dump_channel_id: int):
        self.client = client
        self.dump_channel_id = dump_channel_id

    async def dump_media(self, file_path: str, caption: str = ""):
        """
        Lokalda saqlangan rasm yoki videoni Yopiq kanalga (Dump Channel) yuboradi
        va natijada qolgan toza file_id hamda message_id ni qaytaradi.
        """
        try:
            if file_path.endswith((".mp4", ".mov", ".avi")):
                msg = await self.client.send_video(
                    chat_id=self.dump_channel_id,
                    video=file_path,
                    caption=caption
                )
                file_id = msg.video.file_id
                media_type = "video"
            elif file_path.endswith((".jpg", ".png", ".jpeg")):
                msg = await self.client.send_photo(
                    chat_id=self.dump_channel_id,
                    photo=file_path,
                    caption=caption
                )
                file_id = msg.photo.file_id
                media_type = "photo"
            else:
                msg = await self.client.send_document(
                    chat_id=self.dump_channel_id,
                    document=file_path,
                    caption=caption
                )
                file_id = msg.document.file_id
                media_type = "document"

            return {
                "status": "success",
                "message_id": msg.id,
                "file_id": file_id,
                "media_type": media_type
            }

        except Exception as e:
            return {"status": "error", "message": str(e)}


