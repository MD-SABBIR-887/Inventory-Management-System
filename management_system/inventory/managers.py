from django.contrib.auth.models import BaseUserManager


class CustomUserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fileds):
        if not email:
            raise ValueError("Email is required")
        email = self.normalize_email(email=email)
        extra_fileds.setdefault("username", email)
        user = self.model(email=email, **extra_fileds)
        user.set_password(password)
        user.save()
        
        return user
    
    def create_superuser(self, email, password=None, **extra_fileds):
        extra_fileds.setdefault("is_staff", True)
        extra_fileds.setdefault("is_superuser", True)
        extra_fileds.setdefault("role", "admin")
        
        
        return self.create_user(email, password, **extra_fileds)