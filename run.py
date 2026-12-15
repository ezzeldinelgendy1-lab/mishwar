"""Start Mishwar on this computer:  python run.py"""
import os

from mishwar import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"\n  Mishwar is running:  http://127.0.0.1:{port}\n")
    app.run(port=port)
