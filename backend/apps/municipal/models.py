from django.db import models


class Department(models.Model):
    name = models.CharField(max_length=120, unique=True)
    code = models.CharField(max_length=32, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "municipal_departments"
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class Ward(models.Model):
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=32, unique=True)
    zone = models.CharField(max_length=80, blank=True)
    city = models.CharField(max_length=80, default="Metro City")
    is_active = models.BooleanField(default=True)
    is_snap_eligible = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "municipal_wards"
        ordering = ["code"]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"
