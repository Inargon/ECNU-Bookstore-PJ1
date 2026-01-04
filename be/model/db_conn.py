from be.model import store


class DBConn:
    def __init__(self):
        self.db = store.get_db_conn()

    def user_id_exist(self, user_id):
        user = self.db.user.find_one({"user_id": user_id})
        return user is not None

    def book_id_exist(self, store_id, book_id):
        book = self.db.store.find_one({"store_id": store_id, "book_id": book_id})
        return book is not None

    def store_id_exist(self, store_id):
        store = self.db.user_store.find_one({"store_id": store_id})
        return store is not None
