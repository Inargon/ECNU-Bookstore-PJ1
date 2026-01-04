import logging
from be.model import db_conn
from be.model import error
from be.model import error


class Book(db_conn.DBConn):
    def __init__(self):
        db_conn.DBConn.__init__(self)

    def search_books(
        self,
        keyword: str = "",
        store_id: str = None,
        search_fields: list = None,
        page: int = 1,
        page_size: int = 20
    ) -> (int, str, list, int):
        """
        搜索图书
        :param keyword: 搜索关键词
        :param store_id: 店铺ID，如果为None则全站搜索
        :param search_fields: 搜索字段列表，如["title", "tags", "content", "book_intro", "author"]
        :param page: 页码，从1开始
        :param page_size: 每页数量
        :return: (code, message, books, total)
        """
        try:
            if search_fields is None:
                search_fields = ["title", "tags", "content", "book_intro", "author"]

            query = {}
            
            # 如果指定了店铺，只搜索该店铺的图书
            if store_id:
                if not self.store_id_exist(store_id):
                    return error.error_non_exist_store_id(store_id) + ([], 0)
                # 获取该店铺的所有book_id
                store_books = self.db.store.find({"store_id": store_id}, {"book_id": 1})
                book_ids = [book.get("book_id") for book in store_books]
                query["id"] = {"$in": book_ids}

            # 构建搜索查询
            if keyword:
                # 使用MongoDB的全文索引搜索
                text_query = {"$text": {"$search": keyword}}
                # 或者使用正则表达式进行模糊搜索
                regex_query = {
                    "$or": [
                        {"title": {"$regex": keyword, "$options": "i"}},
                        {"author": {"$regex": keyword, "$options": "i"}},
                        {"tags": {"$regex": keyword, "$options": "i"}},
                        {"book_intro": {"$regex": keyword, "$options": "i"}},
                        {"content": {"$regex": keyword, "$options": "i"}}
                    ]
                }
                # 如果全文索引可用，优先使用全文索引
                try:
                    if store_id:
                        # 组合查询
                        query = {"$and": [query, text_query]}
                    else:
                        query = text_query
                    cursor = self.db.book.find(query)
                except:
                    # 如果全文索引不可用，使用正则表达式
                    if store_id:
                        query = {"$and": [query, regex_query]}
                    else:
                        query = regex_query
                    cursor = self.db.book.find(query)
            else:
                # 没有关键词，返回所有图书
                cursor = self.db.book.find(query)

            # 计算总数（使用count_documents，因为cursor.count()已废弃）
            total = self.db.book.count_documents(query)

            # 分页
            skip = (page - 1) * page_size
            books = list(cursor.skip(skip).limit(page_size))

            # 格式化返回结果
            book_list = []
            for book in books:
                book_info = {
                    "id": book.get("id"),
                    "title": book.get("title", ""),
                    "author": book.get("author", ""),
                    "publisher": book.get("publisher", ""),
                    "original_title": book.get("original_title", ""),
                    "translator": book.get("translator", ""),
                    "pub_year": book.get("pub_year", ""),
                    "pages": book.get("pages", 0),
                    "price": book.get("price", 0),
                    "currency_unit": book.get("currency_unit", ""),
                    "binding": book.get("binding", ""),
                    "isbn": book.get("isbn", ""),
                    "author_intro": book.get("author_intro", ""),
                    "book_intro": book.get("book_intro", ""),
                    "content": book.get("content", ""),
                    "tags": book.get("tags", "")
                }
                book_list.append(book_info)

            return 200, "ok", book_list, total

        except Exception as e:
            logging.error(f"Search books error: {e}")
            return 528, "{}".format(str(e)), [], 0

