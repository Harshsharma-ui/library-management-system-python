"""
Monthly Budget and Savings Advisor - Application Entry Point
Launches the Flask WSGI application locally or provides the app callable for Vercel.
"""

import os
from app import create_app

env_name = os.getenv('FLASK_ENV', 'production' if os.getenv('VERCEL') else 'development')
app = create_app(env_name)

if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    debug_mode = app.config.get('DEBUG', True)

    print("\n" + "=" * 62)
    print("   MONTHLY BUDGET AND SAVINGS ADVISOR")
    print("=" * 62)
    print(f" Environment : {env_name}")
    print(f" Server URL  : http://127.0.0.1:{port}")
    print("=" * 62 + "\n")

    app.run(host='0.0.0.0', port=port, debug=debug_mode, use_reloader=False)
