"""
Monthly Budget and Savings Advisor - Application Factory
Initializes Flask, CSRF protection, File I/O storage, cookie sync, and safe error handlers.
"""

from flask import Flask, render_template, session
from flask_wtf.csrf import CSRFProtect
from config import config_map
from app.storage import FinanceStore
from app.cookie_sync import register_cookie_sync

csrf = CSRFProtect()


def create_app(config_name='default'):
    """Create and configure the Flask application instance."""
    app = Flask(__name__)
    app.config.from_object(config_map[config_name])

    csrf.init_app(app)

    # Attach File I/O + optional Cloud KV / Blob storage engine to the app instance
    app.finance_store = FinanceStore(
        data_file_path=app.config['DATA_FILE_PATH'],
        sample_file_path=app.config['SAMPLE_DATA_PATH'],
        upstash_url=app.config.get('UPSTASH_REDIS_REST_URL', ''),
        upstash_token=app.config.get('UPSTASH_REDIS_REST_TOKEN', ''),
        blob_token=app.config.get('BLOB_READ_WRITE_TOKEN', ''),
        sync_secret=app.config.get('SYNC_SHARED_SECRET', ''),
    )

    register_cookie_sync(app)

    @app.context_processor
    def inject_account_context():
        auth_mode = session.get('auth_mode')
        ws_id = session.get('workspace_id')
        is_auth = auth_mode in ('user', 'demo') and bool(ws_id)
        is_sample = False
        user_rating = 0
        if is_auth:
            try:
                is_sample = app.finance_store.for_workspace(ws_id).is_sample_mode()
                if auth_mode == 'user' and session.get('user_id'):
                    u = app.finance_store.get_user(session.get('user_id'))
                    if u:
                        user_rating = u.app_rating
            except Exception:
                is_sample = False
        return {
            'current_account': {
                'is_authenticated': is_auth,
                'is_demo': auth_mode == 'demo',
                'username': session.get('user_id', ''),
                'full_name': session.get('user_name', ''),
                'workspace_id': ws_id or '',
                'is_sample_mode': is_sample,
                'stay_logged_in': bool(session.get('stay_logged_in', False)),
                'app_rating': user_rating,
            }
        }

    from app.routes import finance_bp
    app.register_blueprint(finance_bp)

    @app.errorhandler(403)
    def forbidden(error):
        return render_template(
            'error.html',
            code=403,
            title='Access Denied',
            message='You do not have permission to access this resource.',
        ), 403

    @app.errorhandler(404)
    def page_not_found(error):
        return render_template(
            'error.html',
            code=404,
            title='Page Not Found',
            message='The requested page or budget view does not exist.',
        ), 404

    @app.errorhandler(500)
    def server_error(error):
        return render_template(
            'error.html',
            code=500,
            title='Server Error',
            message='An unexpected error occurred while processing your request.',
        ), 500

    return app
