from flask import Flask, jsonify, render_template  # agrega render_template
from models import db
import settings
from courses import bp_courses
from assessments import bp_assess

def create_app():
    app = Flask(__name__, template_folder="templates")
    app.config.from_object(settings)

    db.init_app(app)
    with app.app_context():
        db.create_all()

    app.register_blueprint(bp_courses)
    app.register_blueprint(bp_assess)

    @app.get("/health")
    def health():
        return jsonify({"status": "ok"}), 200

    @app.get("/")  # página de inicio
    def index():
        return render_template("index.html")

    # opcional: 404 amigable
    @app.errorhandler(404)
    def not_found(e):
        return (
            "<h2>404 – Ruta no encontrada</h2>"
            "<p>Prueba <a href='/'>/</a>, <a href='/health'>/health</a> o <a href='/courses/'>/courses/</a>.</p>",
            404,
        )

    return app

if __name__ == "__main__":
    app = create_app()
    app.run(debug=True)
