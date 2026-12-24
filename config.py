import os

BOT_TOKEN = os.getenv("BOT_TOKEN", "SIZNING_BOT_TOKENINGIZ")
OWNER_ID = int(os.getenv("OWNER_ID", "123456789"))
BACKUP_CHANNEL_ID = os.getenv("BACKUP_CHANNEL_ID", "")

PAYMENT_CARD = os.getenv("PAYMENT_CARD", "8600 0000 0000 0000")
PAYMENT_OWNER = os.getenv("PAYMENT_OWNER", "Ism Familiya")
VIP_PRICE_TEXT = os.getenv("VIP_PRICE_TEXT", "10 000 so'm (30 kun)")
VIP_DAYS = int(os.getenv("VIP_DAYS", "30"))
