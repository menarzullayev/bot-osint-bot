from pyrogram import Client


class MasterDumper:
    def __init__(self, client: Client, dump_channel_id: int) -> None:
        self.client = client
        self.dump_channel_id = dump_channel_id

    async def dump_media(self, file_path: str, caption: str = "") -> dict[str, object]:
        """
        Lokalda saqlangan rasm yoki videoni Yopiq kanalga (Dump Channel) yuboradi
        va natijada qolgan toza file_id hamda message_id ni qaytaradi.
        """
        try:
            if file_path.endswith((".mp4", ".mov", ".avi")):
                msg = await self.client.send_video(
                    chat_id=self.dump_channel_id, video=file_path, caption=caption
                )
                if msg is None or msg.video is None:
                    raise ValueError("video javobi yo'q")
                file_id = msg.video.file_id
                media_type = "video"
            elif file_path.endswith((".jpg", ".png", ".jpeg")):
                msg = await self.client.send_photo(
                    chat_id=self.dump_channel_id, photo=file_path, caption=caption
                )
                if msg is None or msg.photo is None:
                    raise ValueError("photo javobi yo'q")
                file_id = msg.photo.file_id
                media_type = "photo"
            else:
                msg = await self.client.send_document(
                    chat_id=self.dump_channel_id, document=file_path, caption=caption
                )
                if msg is None or msg.document is None:
                    raise ValueError("document javobi yo'q")
                file_id = msg.document.file_id
                media_type = "document"

            if msg is None:
                raise ValueError("yuborish natijasi yo'q")

            return {
                "status": "success",
                "message_id": msg.id,
                "file_id": file_id,
                "media_type": media_type,
            }

        except Exception as e:
            return {"status": "error", "message": str(e)}
