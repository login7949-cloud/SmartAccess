# ============================================================
# SMARTACCESS WEBSITE CATEGORY OPTIMIZER
# STAGE 15.2.1 - YOUTUBE FILTERING OPTIMIZATION
# ============================================================

from database import get_connection


WEBSITE_DATA = {

    "Education": [
        "google.com",
        "scholar.google.com",
        "classroom.google.com",
        "wikipedia.org",
        "wikimedia.org",
        "britannica.com",
        "coursera.org",
        "udemy.com",
        "edx.org",
        "khanacademy.org",
        "academia.edu",
        "researchgate.net",
        "arxiv.org",
        "jstor.org",
        "springer.com",
        "sciencedirect.com",
        "scholar.google.co.id",
        "kemdikbud.go.id",
        "kemdikdasmen.go.id",
        "kemendikdasmen.go.id",
        "uin-suka.ac.id",
        "um.ac.id",
        "ugm.ac.id",
        "ui.ac.id",
        "unpad.ac.id",
        "its.ac.id",
        "ac.id"
    ],

    "Social Media": [
        "facebook.com",
        "fb.com",
        "instagram.com",
        "tiktok.com",
        "twitter.com",
        "x.com",
        "threads.net",
        "snapchat.com",
        "pinterest.com",
        "reddit.com",
        "tumblr.com",
        "linkedin.com",
        "discord.com",
        "telegram.org",
        "web.telegram.org",
        "whatsapp.com",
        "web.whatsapp.com",
        "messenger.com",
        "line.me",
        "weibo.com"
    ],

    "Gaming": [
        "roblox.com",
        "steampowered.com",
        "store.steampowered.com",
        "steamcommunity.com",
        "epicgames.com",
        "minecraft.net",
        "mojang.com",
        "playstation.com",
        "xbox.com",
        "ea.com",
        "ubisoft.com",
        "riotgames.com",
        "leagueoflegends.com",
        "valorant.com",
        "battle.net",
        "blizzard.com",
        "twitch.tv",
        "chess.com",
        "lichess.org",
        "garena.com",
        "freefiremobile.com",
        "pubg.com"
    ],

    "Entertainment": [

        # YouTube main domains
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "music.youtube.com",
        "youtube.net",
        "youtu.be",
        "youtube-nocookie.com",

        # YouTube local suffix test
        "youtube.com.mshome.net",

        # YouTube application and video delivery
        "googlevideo.com",
        "ytimg.com",

        # YouTube API
        "youtubei.googleapis.com",
        "youtube.googleapis.com",

        # Other entertainment
        "netflix.com",
        "disneyplus.com",
        "disney.com",
        "primevideo.com",
        "max.com",
        "hbomax.com",
        "spotify.com",
        "soundcloud.com",
        "vimeo.com",
        "dailymotion.com",
        "bilibili.com",
        "iq.com",
        "wetv.vip",
        "viu.com",
        "crunchyroll.com",
        "hotstar.com",
        "vidio.com",
        "wetv.com",
        "imdb.com",
        "rottentomatoes.com"
    ],

    "Shopping": [
        "shopee.co.id",
        "shopee.com",
        "tokopedia.com",
        "lazada.co.id",
        "lazada.com",
        "bukalapak.com",
        "blibli.com",
        "tiktokshop.com",
        "amazon.com",
        "amazon.co.id",
        "aliexpress.com",
        "ebay.com",
        "temu.com",
        "shein.com",
        "zalora.co.id",
        "olx.co.id",
        "carousell.com",
        "ikea.com",
        "alfagift.id",
        "klikindomaret.com"
    ],

    "News": [
        "kompas.com",
        "detik.com",
        "cnnindonesia.com",
        "bbc.com",
        "bbc.co.uk",
        "reuters.com",
        "apnews.com",
        "tempo.co",
        "liputan6.com",
        "tribunnews.com",
        "merdeka.com",
        "antaranews.com",
        "republika.co.id",
        "sindonews.com",
        "cnbcindonesia.com",
        "kumparan.com",
        "voaindonesia.com",
        "theguardian.com",
        "nytimes.com",
        "aljazeera.com"
    ],

    "Other": [
        "discover-pa.googleapis.com"
    ],

    "Malicious": [
        # Managed separately through verified
        # threat intelligence and test domains.
    ]
}


# ============================================================
# DOMAIN NORMALIZATION
# ============================================================

def normalize_domain(domain):

    return str(domain).strip().lower().rstrip(".")


# ============================================================
# DATABASE OPTIMIZATION
# ============================================================

def optimize_database():

    conn = get_connection()

    try:

        cursor = conn.cursor()

        categories = {}

        inserted = 0
        updated = 0

        # CREATE / GET CATEGORIES

        for category_name in WEBSITE_DATA:

            row = cursor.execute("""
                SELECT id
                FROM categories
                WHERE LOWER(name) = LOWER(?)
            """, (category_name,)).fetchone()

            if row:

                categories[category_name] = row["id"]

            else:

                cursor.execute("""
                    INSERT INTO categories (
                        name, description
                    )
                    VALUES (?, ?)
                """, (
                    category_name,
                    category_name + " websites"
                ))

                categories[category_name] = cursor.lastrowid

        # INSERT / UPDATE DOMAINS

        for category_name, domains in WEBSITE_DATA.items():

            category_id = categories[category_name]

            for domain in set(domains):

                domain = normalize_domain(domain)

                existing = cursor.execute("""
                    SELECT id, category_id
                    FROM websites
                    WHERE LOWER(domain) = ?
                """, (domain,)).fetchone()

                if existing:

                    if existing["category_id"] != category_id:

                        cursor.execute("""
                            UPDATE websites
                            SET category_id = ?
                            WHERE id = ?
                        """, (
                            category_id,
                            existing["id"]
                        ))

                        updated += 1

                else:

                    cursor.execute("""
                        INSERT INTO websites (
                            domain, category_id
                        )
                        VALUES (?, ?)
                    """, (
                        domain,
                        category_id
                    ))

                    inserted += 1

        conn.commit()

        # YOUTUBE VERIFICATION

        youtube_domains = [
            "youtube.com",
            "www.youtube.com",
            "m.youtube.com",
            "music.youtube.com",
            "youtube.com.mshome.net",
            "googlevideo.com",
            "ytimg.com",
            "youtubei.googleapis.com",
            "youtube.googleapis.com"
        ]

        print("\nYOUTUBE DOMAIN VERIFICATION")

        youtube_passed = 0

        for domain in youtube_domains:

            row = cursor.execute("""
                SELECT c.name AS category
                FROM websites w
                JOIN categories c
                    ON w.category_id = c.id
                WHERE LOWER(w.domain) = ?
            """, (domain,)).fetchone()

            if row and row["category"] == "Entertainment":

                print("[PASS]", domain, "-> Entertainment")
                youtube_passed += 1

            else:

                print("[FAIL]", domain, "-> NOT VERIFIED")

        # GOOGLE DOMAIN VERIFICATION

        print("\nGOOGLE DOMAIN VERIFICATION")

        discover = cursor.execute("""
            SELECT c.name AS category
            FROM websites w
            JOIN categories c
                ON w.category_id = c.id
            WHERE LOWER(w.domain) = ?
        """, (
            "discover-pa.googleapis.com",
        )).fetchone()

        if discover and discover["category"] == "Other":

            print(
                "[PASS] discover-pa.googleapis.com -> Other"
            )

        else:

            print(
                "[FAIL] discover-pa.googleapis.com"
            )

        # DATABASE SUMMARY

        total = cursor.execute("""
            SELECT COUNT(*) FROM websites
        """).fetchone()[0]

        print("\n" + "=" * 60)
        print(" SMARTACCESS FILTERING OPTIMIZER")
        print("=" * 60)

        print("[SUCCESS] Database optimized.")
        print("[SUCCESS] New domains:", inserted)
        print("[SUCCESS] Updated mappings:", updated)
        print("[SUCCESS] Total registered domains:", total)

        print("\nCATEGORY SUMMARY")

        rows = cursor.execute("""
            SELECT
                c.name,
                COUNT(w.id) AS total
            FROM categories c
            LEFT JOIN websites w
                ON c.id = w.category_id
            GROUP BY c.id
            ORDER BY c.id
        """).fetchall()

        for row in rows:

            print(
                f"[OK] {row['name']}: {row['total']} domains"
            )

        print(
            "\nYOUTUBE VERIFIED:",
            youtube_passed,
            "/",
            len(youtube_domains)
        )

        print("=" * 60)

    except Exception:

        conn.rollback()
        raise

    finally:

        conn.close()


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":

    optimize_database()