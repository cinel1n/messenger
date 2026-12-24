import json
from .utils import check_message_rate_limit
from channels.db import database_sync_to_async
from channels.generic.websocket import WebsocketConsumer, AsyncWebsocketConsumer
from login.models import User
from django.utils.decorators import method_decorator
from .models import Event, Message, Group, GroupMemberModel, AttachmentsModel
from login.models import UserBlockModel
from django_ratelimit.decorators import ratelimit
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.db.models import Q
import time

def data_attachment(att):
    if att.kind == AttachmentsModel.Kind.IMAGE:
        # просмотр 
        url = att.file.url
    else:
        # скачивание файла 
        url = reverse("attachments-download", args=[att.id, ])

    return {
        "id": att.id,
        "url": url, 
        "name": att.original_name,
        "kind": att.kind
 
    }

class GroupConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user = self.scope["user"]

        if not self.user.is_authenticated:
            return await self.send(text_data=json.dumps({
                    "type":"error", 
                    "message": "you is not authenticated"
                }))

        # персональная группа для точечных команд конкретному пользователю
        self.user_channel_group = f"user_{self.user.pk}"
        await self.channel_layer.group_add(self.user_channel_group, self.channel_name)

        await self.accept() # установление соединения
    

    async def valid_text_data(self,type=None, message_content=None, pk_attachment=None):
        if type != "text_message":
            await self.send(text_data=json.dumps({
                "type": "error",
                "message":"Empty message or incorect type"
            }))
            return False
        
        if type=="text_message" and  \
            (message_content is None or 
            len(message_content) > 4096 or 
             message_content.strip() == "") and pk_attachment is None:

            await self.send(text_data=json.dumps({
                "type": "error",
                "message":"message too long or empry"
            }))
            return False

        return True

    @database_sync_to_async
    def count_read_messages(self, group, id_message):
        GroupMemberModel.objects.filter(
            group=group, user=self.user, last_read_message_id__lt=id_message
        ).update(last_read_message_id=id_message)
    
    
    
    async def data_text_message(self):
        message_content = self.text_data.get("message", None)
        pk_attachments = self.text_data.get("pk_attachments", [])

        if self.group.type == Group.GroupType.PRIVATE:
            user1 = self.member_ids[0]
            user2 = self.member_ids[1]
            if await UserBlockModel.objects.filter(
                    Q(block_creater=user1, block_receiver=user2) |
                    Q(block_creater=user2, block_receiver=user1)
                ).aexists():
                await self.send(text_data=json.dumps({
                    "type":"error", 
                    "message": "You cannot message this user"
                }))

                return 

        # провека на содержание сообщения
        for pk_attachment in pk_attachments:
            if not await self.valid_text_data(self.type, message_content, pk_attachment) and \
                (pk_attachment == 0 or pk_attachment is None):
                return 

        # Проверка на спам 
        if not await check_message_rate_limit(self.user.id):
            await self.send(text_data=json.dumps({
                "type": "error",
                "message":"Too many messages. Try again later"
            }))
            return 


        payload = {
            "type":"text_message", 
            "group_uuid": self.group_uuid, 
            "author": self.user.username, 
            "avatar": self.user.get_avatar_url(),
        }

        message = await database_sync_to_async(Message.objects.create)(
            author=self.user,
            content=message_content if message_content else "",
            group=self.group
        )     
        payload["message"] = message_content
        payload["message_id"] = message.id
        payload["attachments"] = []

        for pk_attachment in pk_attachments:
            if pk_attachment is not None and pk_attachment != 0:
                attachment = await database_sync_to_async(AttachmentsModel.objects.get)(pk=pk_attachment, author=self.user)
                attachment.message = message
                await database_sync_to_async(attachment.save)()

            payload["attachments"].append(data_attachment(att=attachment))

        for id_member in self.member_ids:
            await self.channel_layer.group_send(
                f"user_{id_member}",
                {
                    "type": "text_message",
                    "payload": payload
                }
            )
    
    
    async def data_count_read(self):
        id_message_read = int(self.text_data.get("id_message_read", None))

        companion = [i for i in self.member_ids if i != self.user.id][0]

        payload = {
            "type": "count_read", 
            "group_uuid": str(self.group.uuid), 
            "id_message_read":id_message_read, 
        }
        # отправка нашему собеседнику событие, что мы прочитали сообщение 
        await self.channel_layer.group_send(
            f"user_{companion}", 
            {   
                "type": "count_read", 
                "payload":payload, 
            }
        )
    
    
    async def data_read(self):
        try:
            id_message = int(self.text_data.get("message_id", None))

        except (ValueError, ValueError):
            return self.self.send(text_data=json.dumps({
            "type": "error",
            "message":f"json decode error: {id_message}"
        }))

        if id_message is not None:
            await self.count_read_messages(self.group, id_message) 

        return
        
    
    async def data_typing(self):
        now = time.monotonic()
        if now - getattr(self, "_last_typing", 0) < 1:          
            return

        self._last_typing = now
        payload = {
            "type": "typing",
            "group_uuid": self.group_uuid, 
            "author": self.user.username
        }
        for id_member in self.member_ids:
            await self.channel_layer.group_send( 
                f"user_{id_member}",
                {
                    "type": "typing_event",
                    "payload": payload
                }
                )
        return 

    async def receive(self, text_data=None, bytes_data=None):
        try:
            self.text_data = json.loads(text_data)

        except json.JSONDecodeError as decode:
            await self.send(text_data=json.dumps({
                "type": "error",
                "message":f"json decode error: {decode.msg}"
            }))
            return 


        self.type = self.text_data.get("type", None)


        self.group_uuid = self.text_data.get("group_uuid")

        self.group = await database_sync_to_async(Group.objects.get)(
            uuid=self.group_uuid,
            members=self.user
        )

        self.member_ids = [
            id_member async for id_member in self.group.members.values_list("id", flat=True)
        ]
        
        if self.type == "typing":
            return await self.data_typing()
            
        # Если событие - пересчет последнего прочитанного сообщения 
        elif self.type == "read":
            return await self.data_read()
             
        elif self.type == "count_read" and self.group.type == self.group.GroupType.PRIVATE:
            return await self.data_count_read()
             
        elif self.type == "text_message":
            await self.data_text_message()

        else:
            await self.send(text_data=json.dumps({
                "type": "error",
                "message":f"unknown event"
            }))



    async def typing_event(self, event):
        payload = event.get("payload")
        await self.send(json.dumps(payload))

    async def count_read(self, event):
        payload = event.get("payload")
        await self.send(json.dumps(payload))

    async def text_message(self, event):
        payload = event.get("payload")
        await self.send(json.dumps(payload))

    async def force_block(self, event):

        payload = event.get("payload")
        await self.send(json.dumps(payload))

    async def event_message(self, event):
        payload = event.get("payload")
        await self.send(json.dumps(payload))

    async def delete_message(self, event):
        await self.send(json.dumps(event))
        
    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(
            self.user_channel_group,
            self.channel_name
        )
        if hasattr(self, "user_channel_group"): 
            await self.channel_layer.group_discard(self.user_channel_group, self.channel_name)

    async def force_disconnect(self, event):
        await self.close()