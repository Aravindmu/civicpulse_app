from channels.generic.websocket import AsyncJsonWebsocketConsumer


class NotificationConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4001)
            return

        self.user_group = f"user_{user.id}"
        await self.channel_layer.group_add(self.user_group, self.channel_name)

        if user.user_category == "MUNICIPAL":
            await self.channel_layer.group_add("municipal_staff", self.channel_name)

        await self.accept()
        await self.send_json({"type": "connection_established", "userId": user.id})

    async def disconnect(self, close_code):
        if hasattr(self, "user_group"):
            await self.channel_layer.group_discard(self.user_group, self.channel_name)
        user = self.scope.get("user")
        if user and user.is_authenticated and getattr(user, "user_category", "") == "MUNICIPAL":
            await self.channel_layer.group_discard("municipal_staff", self.channel_name)

    async def notification_message(self, event):
        await self.send_json(event["data"])
