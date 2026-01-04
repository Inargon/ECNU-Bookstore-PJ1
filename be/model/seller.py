import json
import logging
from be.model import error
from be.model import db_conn


class Seller(db_conn.DBConn):
    def __init__(self):
        db_conn.DBConn.__init__(self)

    def add_book(
        self,
        user_id: str,
        store_id: str,
        book_id: str,
        book_json_str: str,
        stock_level: int,
    ):
        try:
            if not self.user_id_exist(user_id):
                return error.error_non_exist_user_id(user_id)
            if not self.store_id_exist(store_id):
                return error.error_non_exist_store_id(store_id)
            if self.book_id_exist(store_id, book_id):
                return error.error_exist_book_id(book_id)

            self.db.store.insert_one({
                "store_id": store_id,
                "book_id": book_id,
                "book_info": book_json_str,
                "stock_level": stock_level
            })
        except Exception as e:
            logging.error(f"Add book error: {e}")
            return 528, "{}".format(str(e))
        return 200, "ok"

    def add_stock_level(
        self, user_id: str, store_id: str, book_id: str, add_stock_level: int
    ):
        try:
            if not self.user_id_exist(user_id):
                return error.error_non_exist_user_id(user_id)
            if not self.store_id_exist(store_id):
                return error.error_non_exist_store_id(store_id)
            if not self.book_id_exist(store_id, book_id):
                return error.error_non_exist_book_id(book_id)

            self.db.store.update_one(
                {"store_id": store_id, "book_id": book_id},
                {"$inc": {"stock_level": add_stock_level}}
            )
        except Exception as e:
            logging.error(f"Add stock level error: {e}")
            return 528, "{}".format(str(e))
        return 200, "ok"

    def create_store(self, user_id: str, store_id: str) -> (int, str):
        try:
            if not self.user_id_exist(user_id):
                return error.error_non_exist_user_id(user_id)
            if self.store_id_exist(store_id):
                return error.error_exist_store_id(store_id)
            self.db.user_store.insert_one({
                "store_id": store_id,
                "user_id": user_id
            })
        except Exception as e:
            logging.error(f"Create store error: {e}")
            return 528, "{}".format(str(e))
        return 200, "ok"

    def ship_order(self, user_id: str, store_id: str, order_id: str) -> (int, str):
        """发货功能"""
        try:
            # 验证店铺所有权
            store_doc = self.db.user_store.find_one({"store_id": store_id, "user_id": user_id})
            if store_doc is None:
                return error.error_authorization_fail()

            # 查找订单
            order = self.db.new_order.find_one({"order_id": order_id, "store_id": store_id})
            if order is None:
                return error.error_invalid_order_id(order_id)

            if order.get("status") != "待发货":
                return 523, "订单状态不允许发货"

            # 更新订单状态为"待收货"
            import time
            self.db.new_order.update_one(
                {"order_id": order_id},
                {"$set": {"status": "待收货", "ship_time": time.time()}}
            )

        except Exception as e:
            logging.error(f"Ship order error: {e}")
            return 528, "{}".format(str(e))

        return 200, "ok"
