# ============================================================
# SMARTACCESS MALICIOUS DOMAIN OPTIMIZER
# STAGE 15.2
# ============================================================

from database import get_connection

MALICIOUS_DOMAINS = [
    "urlfiltering.paloaltonetworks.com"
]

def optimize_malicious():

    conn = get_connection()

    try:

        cursor = conn.cursor()

        # ENSURE MALICIOUS CATEGORY EXISTS

        cursor.execute("""
            INSERT OR IGNORE INTO categories
            (name, description)
            VALUES (
                'Malicious',
                'Verified malicious and security test domains'
            )
        """)

        category = cursor.execute("""
            SELECT id
            FROM categories
            WHERE name = 'Malicious'
        """).fetchone()

        category_id = category["id"]

        inserted = 0
        updated = 0

        for domain in MALICIOUS_DOMAINS:

            existing = cursor.execute("""
                SELECT id, category_id
                FROM websites
                WHERE LOWER(domain) = LOWER(?)
            """, (domain,)).fetchone()

            if existing:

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
                        domain,
                        category_id
                    )
                    VALUES (?, ?)
                """, (
                    domain,
                    category_id
                ))

                inserted += 1

        conn.commit()

        # VERIFY RESULT

        result = cursor.execute("""
            SELECT
                w.domain,
                c.name AS category
            FROM websites w
            JOIN categories c
                ON w.category_id = c.id
            WHERE LOWER(w.domain) = LOWER(?)
        """, (
            "urlfiltering.paloaltonetworks.com",
        )).fetchone()

        print("=" * 60)
        print(" SMARTACCESS MALICIOUS DOMAIN OPTIMIZER")
        print("=" * 60)

        print("[SUCCESS] Malicious category initialized.")
        print("[SUCCESS] Inserted:", inserted)
        print("[SUCCESS] Updated:", updated)

        if result and result["category"] == "Malicious":

            print("[PASS] Domain correctly classified.")
            print("[DOMAIN]", result["domain"])
            print("[CATEGORY]", result["category"])

        else:

            print("[FAIL] Domain classification failed.")

        print("=" * 60)

    except Exception as error:

        conn.rollback()

        print("[ERROR]", error)

        raise

    finally:

        conn.close()


if __name__ == "__main__":

    optimize_malicious()