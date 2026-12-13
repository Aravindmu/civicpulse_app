from django.core.management.base import BaseCommand

from apps.accounts.models import User
from apps.contributions.models import ContributionCategory
from apps.core.mongo import ensure_mongo_indexes
from apps.municipal.models import Department, Ward
from apps.rewards.models import Badge, GiftItem, RewardPolicyConfig, ScratchCardRewardTier


class Command(BaseCommand):
    help = "Seed initial departments, wards, snap categories, reward policies, badges, and gifts."

    def add_arguments(self, parser):
        parser.add_argument("--with-demo-users", action="store_true", help="Create local demo accounts for development.")
        parser.add_argument("--demo-password", type=str, default="", help="Password for demo users when --with-demo-users is set.")

    def handle(self, *args, **options):
        try:
            ensure_mongo_indexes()
        except Exception as exc:
            self.stdout.write(self.style.WARNING(f"MongoDB index setup skipped: {exc}"))

        departments = [
            ("SAN", "Sanitation & Waste Management", "Solid waste collection, street sweeping, and dumping control"),
            ("PWD", "Public Works & Roads", "Road repairs, potholes, footpaths, and civic maintenance"),
            ("WSD", "Water Supply & Drainage", "Stormwater drains, water leaks, and water body cleaning"),
            ("PRK", "Parks & Green Spaces", "Tree plantation, public parks, and urban forestry"),
            ("ELC", "Street Lighting & Electrical", "Public street lights and municipal electrical assets"),
        ]
        for code, name, desc in departments:
            Department.objects.get_or_create(code=code, defaults={"name": name, "description": desc})

        wards = [
            ("W-01", "Central Market Ward", "North Zone"),
            ("W-02", "Greenwood Avenue Ward", "East Zone"),
            ("W-03", "Riverside Lake Ward", "South Zone"),
            ("W-04", "Tech Park Corridor", "West Zone"),
            ("W-05", "Old Heritage Town", "Central Zone"),
        ]
        for code, name, zone in wards:
            Ward.objects.get_or_create(code=code, defaults={"name": name, "zone": zone})

        categories = [
            ("water-logging", "Water-Logging", 30, "CRITICAL", False, "Flooded roads, blocked stormwater drains, or standing water"),
            ("exposed-wire", "Exposed Wire", 40, "CRITICAL", False, "Exposed electrical wires, sparking transformers, or downed cables"),
            ("pothole", "Pothole", 25, "HIGH", False, "Deep road potholes, damaged asphalt, or traffic hazards"),
            ("broken-streetlight", "Broken Streetlight", 20, "MEDIUM", False, "Dark street poles, flickering lamps, or damaged fixtures"),
            ("clean-public-space", "Cleaning Public Spaces", 20, "MEDIUM", False, "Cleaning parks, footpaths, or public plazas"),
            ("waste-segregation", "Waste Segregation Activity", 15, "LOW", False, "Verified dry/wet waste segregation at source"),
            ("tree-planting", "Tree Planting Contribution", 30, "LOW", True, "Planting and protecting saplings in approved zones"),
            ("illegal-dumping", "Verified Illegal Dumping Report", 25, "HIGH", True, "Geo-tagged evidence of illegal waste dumping"),
            ("community-cleanup", "Community Cleanup Participation", 40, "MEDIUM", False, "Participating in organized ward cleanup drives"),
            ("public-improvement", "Public-Space Improvement", 30, "MEDIUM", False, "Restoring benches, signage, or water bodies"),
        ]
        for slug, name, pts, severity, req_gps, desc in categories:
            ContributionCategory.objects.update_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "default_points": pts,
                    "default_severity": severity,
                    "requires_gps": req_gps,
                    "description": desc,
                },
            )

        RewardPolicyConfig.objects.get_or_create(
            name="default",
            defaults={
                "points_per_scratch_card": 50,
                "bonus_threshold_points": 200,
                "scratch_card_expiry_days": 30,
                "max_daily_points_per_citizen": 200,
            },
        )

        tiers = [
            ("10 Bonus Points", ScratchCardRewardTier.REWARD_BONUS_POINTS, 10, "10 Bonus Civic Points", 40),
            ("25 Bonus Points", ScratchCardRewardTier.REWARD_BONUS_POINTS, 25, "25 Bonus Civic Points", 20),
            ("Eco Tote Voucher", ScratchCardRewardTier.REWARD_ECO_GIFT, 0, "Free Municipal Eco Tote Bag Voucher", 15),
            ("Water Bottle Voucher", ScratchCardRewardTier.REWARD_VOUCHER, 0, "Reusable Steel Bottle Pickup Voucher", 10),
            ("Local Green Coupon", ScratchCardRewardTier.REWARD_COUPON, 0, "15% Off Local Farmers Market Coupon", 15),
        ]
        for name, rtype, bpts, label, weight in tiers:
            ScratchCardRewardTier.objects.get_or_create(
                name=name,
                defaults={"reward_type": rtype, "bonus_points": bpts, "reward_label": label, "weight": weight},
            )

        badges = [
            ("first-contribution", "First Contribution", "Completed your first verified civic snap", "sparkles", Badge.CRITERIA_CONTRIBUTIONS, 1),
            ("five-verified-snaps", "Five Verified Snaps", "Had 5 civic contributions verified by officers", "shield-check", Badge.CRITERIA_CONTRIBUTIONS, 5),
            ("clean-ward-champion", "Clean Ward Champion", "Earned 250 lifetime civic reward points", "trophy", Badge.CRITERIA_LIFETIME_POINTS, 250),
            ("environmental-hero", "Environmental Hero", "Earned 1000 lifetime civic reward points", "leaf", Badge.CRITERIA_LIFETIME_POINTS, 1000),
            ("streak-7", "7-Day Civic Streak", "Maintained 7 consecutive days of participation", "flame", Badge.CRITERIA_STREAK, 7),
            ("streak-30", "30-Day Participation Streak", "Maintained 30 consecutive days of participation", "crown", Badge.CRITERIA_STREAK, 30),
        ]
        for code, name, desc, icon, ctype, thresh in badges:
            Badge.objects.get_or_create(
                code=code,
                defaults={"name": name, "description": desc, "icon_name": icon, "criteria_type": ctype, "threshold": thresh},
            )

        gifts = [
            ("organic-seed-kit", "Organic Seed Starter Kit", "Native flowering and herb seeds for home gardening", "Eco Goods", 40, 100, False),
            ("canvas-eco-tote", "Municipal Eco Tote Bag", "Heavy-duty reusable cotton tote bag", "Eco Goods", 60, 75, False),
            ("steel-water-bottle", "Insulated Steel Water Bottle", "750ml BPA-free stainless steel bottle", "Eco Goods", 120, 40, False),
            ("local-market-voucher", "Green Market Rs.250 Voucher", "Redeemable at certified municipal zero-waste stalls", "Vouchers", 180, 30, False),
            ("home-compost-bin", "Home Composting Bin Kit", "25L aerobic kitchen waste composter with microbes", "Sustainability", 300, 15, True),
        ]
        for slug, name, desc, cat, pts, stock, manual in gifts:
            GiftItem.objects.get_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "description": desc,
                    "category": cat,
                    "points_required": pts,
                    "stock_quantity": stock,
                    "requires_manual_approval": manual,
                },
            )

        if options["with_demo_users"]:
            demo_pw = options["demo_password"]
            if len(demo_pw) < 8:
                raise ValueError("--demo-password must be at least 8 characters when --with-demo-users is used.")
            w1 = Ward.objects.first()
            d1 = Department.objects.first()
            if not User.objects.filter(username="superadmin").exists():
                u = User(
                    username="superadmin",
                    email="superadmin@municipal.local",
                    first_name="System",
                    last_name="Admin",
                    user_category=User.CATEGORY_MUNICIPAL,
                    municipal_role=User.ROLE_SUPER_ADMIN,
                    employee_code="EMP-001",
                    is_verified=True,
                    is_staff=True,
                    is_superuser=True,
                )
                u.set_password(demo_pw)
                u.save()
            if not User.objects.filter(username="wardofficer1").exists():
                u = User(
                    username="wardofficer1",
                    email="ward1@municipal.local",
                    first_name="Priya",
                    last_name="Nair",
                    user_category=User.CATEGORY_MUNICIPAL,
                    municipal_role=User.ROLE_WARD_OFFICER,
                    ward=w1,
                    department=d1,
                    employee_code="EMP-101",
                    is_verified=True,
                )
                u.set_password(demo_pw)
                u.save()
            if not User.objects.filter(username="citizen1").exists():
                u = User(
                    username="citizen1",
                    email="citizen1@example.com",
                    first_name="Aarav",
                    last_name="Sharma",
                    display_name="Aarav S.",
                    user_category=User.CATEGORY_CITIZEN,
                    ward=w1,
                    is_verified=True,
                )
                u.set_password(demo_pw)
                u.save()

        self.stdout.write(self.style.SUCCESS("Seeded municipal platform data successfully."))
