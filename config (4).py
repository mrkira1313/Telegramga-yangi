import os

BOT_TOKEN = os.getenv("BOT_TOKEN", "SIZNING_BOT_TOKENINGIZ")
OWNER_ID = int(os.getenv("OWNER_ID", "123456789"))
BACKUP_CHANNEL_ID = os.getenv("BACKUP_CHANNEL_ID", "")

# Boshlang'ich standart sozlamalar (keyinchalik bot ichidan o'zgartiriladi)
DEFAULT_CURRENCY = os.getenv("DEFAULT_CURRENCY", "so'm")
DEFAULT_VIP_PRICE = int(os.getenv("DEFAULT_VIP_PRICE", "25000"))
DEFAULT_STUDIO_NAME = os.getenv("DEFAULT_STUDIO_NAME", "FORTIS")
DEFAULT_PAYMENT_CARD = os.getenv("PAYMENT_CARD", "8600 0000 0000 0000")
DEFAULT_PAYMENT_OWNER = os.getenv("PAYMENT_OWNER", "Ism Familiya")
