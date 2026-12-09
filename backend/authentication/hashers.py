from django.contrib.auth.hashers import PBKDF2PasswordHasher


class AgendAppPBKDF2PasswordHasher(PBKDF2PasswordHasher):
    iterations = 600_000
