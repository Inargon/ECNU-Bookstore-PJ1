from flask import Blueprint
from flask import request
from flask import jsonify
from be.model.book import Book

bp_book = Blueprint("book", __name__, url_prefix="/book")


@bp_book.route("/search", methods=["POST"])
def search_books():
    """搜索图书接口"""
    keyword: str = request.json.get("keyword", "")
    store_id: str = request.json.get("store_id", None)
    search_fields: list = request.json.get("search_fields", None)
    page: int = request.json.get("page", 1)
    page_size: int = request.json.get("page_size", 20)
    
    b = Book()
    code, message, books, total = b.search_books(
        keyword=keyword,
        store_id=store_id,
        search_fields=search_fields,
        page=page,
        page_size=page_size
    )
    return jsonify({
        "message": message,
        "books": books,
        "total": total,
        "page": page,
        "page_size": page_size
    }), code

