
import app

con = app.db()

rows = con.execute(
    "SELECT id, username, email, role FROM users WHERE role = ?",
    ("admin",)
).fetchall()

print("\n========== ADMIN ACCOUNTS ==========")

if rows:
    for row in rows:
        print("ID:", row["id"])
        print("Username:", row["username"])
        print("Email:", row["email"])
        print("Role:", row["role"])
else:
    print("No admin account found.")

con.close()
