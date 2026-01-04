import uuid
import json
import logging
import time
from be.model import db_conn
from be.model import error


class Buyer(db_conn.DBConn):
    def __init__(self):
        db_conn.DBConn.__init__(self)

    def new_order(
        self, user_id: str, store_id: str, id_and_count: [(str, int)]
    ) -> (int, str, str):
        order_id = ""
        try:
            if not self.user_id_exist(user_id):
                return error.error_non_exist_user_id(user_id) + (order_id,)
            if not self.store_id_exist(store_id):
                return error.error_non_exist_store_id(store_id) + (order_id,)
            uid = "{}_{}_{}".format(user_id, store_id, str(uuid.uuid1()))

            for book_id, count in id_and_count:
                book = self.db.store.find_one({"store_id": store_id, "book_id": book_id})
                if book is None:
                    return error.error_non_exist_book_id(book_id) + (order_id,)

                stock_level = book.get("stock_level", 0)
                book_info = book.get("book_info")
                book_info_json = json.loads(book_info) if isinstance(book_info, str) else book_info
                price = book_info_json.get("price")

                if stock_level < count:
                    return error.error_stock_level_low(book_id) + (order_id,)

                # 使用原子操作更新库存
                result = self.db.store.update_one(
                    {"store_id": store_id, "book_id": book_id, "stock_level": {"$gte": count}},
                    {"$inc": {"stock_level": -count}}
                )
                if result.matched_count == 0:
                    return error.error_stock_level_low(book_id) + (order_id,)

                # 插入订单详情
                self.db.new_order_detail.insert_one({
                    "order_id": uid,
                    "book_id": book_id,
                    "count": count,
                    "price": price
                })

            # 插入订单，状态为"待付款"
            self.db.new_order.insert_one({
                "order_id": uid,
                "store_id": store_id,
                "user_id": user_id,
                "status": "待付款",
                "create_time": time.time()
            })
            order_id = uid
        except Exception as e:
            logging.error(f"New order error: {e}")
            return 528, "{}".format(str(e)), ""
        return 200, "ok", order_id

    def payment(self, user_id: str, password: str, order_id: str) -> (int, str):
        try:
            order = self.db.new_order.find_one({"order_id": order_id})
            if order is None:
                return error.error_invalid_order_id(order_id)

            buyer_id = order.get("user_id")
            store_id = order.get("store_id")
            order_status = order.get("status", "待付款")

            if buyer_id != user_id:
                return error.error_authorization_fail()

            if order_status != "待付款":
                return 520, "订单状态不允许付款"

            user_doc = self.db.user.find_one({"user_id": buyer_id})
            if user_doc is None:
                return error.error_non_exist_user_id(buyer_id)
            balance = user_doc.get("balance", 0)
            if password != user_doc.get("password"):
                return error.error_authorization_fail()

            store_doc = self.db.user_store.find_one({"store_id": store_id})
            if store_doc is None:
                return error.error_non_exist_store_id(store_id)

            seller_id = store_doc.get("user_id")

            if not self.user_id_exist(seller_id):
                return error.error_non_exist_user_id(seller_id)

            # 计算总价
            order_details = self.db.new_order_detail.find({"order_id": order_id})
            total_price = 0
            for detail in order_details:
                count = detail.get("count", 0)
                price = detail.get("price", 0)
                total_price = total_price + price * count

            if balance < total_price:
                return error.error_not_sufficient_funds(order_id)

            # 更新买家余额（原子操作）
            result = self.db.user.update_one(
                {"user_id": buyer_id, "balance": {"$gte": total_price}},
                {"$inc": {"balance": -total_price}}
            )
            if result.matched_count == 0:
                return error.error_not_sufficient_funds(order_id)

            # 更新卖家余额
            result = self.db.user.update_one(
                {"user_id": seller_id},
                {"$inc": {"balance": total_price}}
            )
            if result.matched_count == 0:
                return error.error_non_exist_user_id(seller_id)

            # 更新订单状态为"待发货"
            self.db.new_order.update_one(
                {"order_id": order_id},
                {"$set": {"status": "待发货", "pay_time": time.time()}}
            )

        except Exception as e:
            logging.error(f"Payment error: {e}")
            return 528, "{}".format(str(e))

        return 200, "ok"

    def add_funds(self, user_id, password, add_value) -> (int, str):
        try:
            user = self.db.user.find_one({"user_id": user_id})
            if user is None:
                return error.error_authorization_fail()

            if user.get("password") != password:
                return error.error_authorization_fail()

            result = self.db.user.update_one(
                {"user_id": user_id},
                {"$inc": {"balance": add_value}}
            )
            if result.matched_count == 0:
                return error.error_non_exist_user_id(user_id)

        except Exception as e:
            logging.error(f"Add funds error: {e}")
            return 528, "{}".format(str(e))

        return 200, "ok"

    def receive_order(self, user_id: str, order_id: str) -> (int, str):
        """收货功能"""
        try:
            order = self.db.new_order.find_one({"order_id": order_id})
            if order is None:
                return error.error_invalid_order_id(order_id)

            if order.get("user_id") != user_id:
                return error.error_authorization_fail()

            if order.get("status") != "待收货":
                return 521, "订单状态不允许收货"

            # 更新订单状态为"已完成"
            self.db.new_order.update_one(
                {"order_id": order_id},
                {"$set": {"status": "已完成", "receive_time": time.time()}}
            )

        except Exception as e:
            logging.error(f"Receive order error: {e}")
            return 528, "{}".format(str(e))

        return 200, "ok"

    def query_order(self, user_id: str) -> (int, str, list):
        """查询用户的历史订单"""
        try:
            orders = list(self.db.new_order.find({"user_id": user_id}).sort("create_time", -1))
            order_list = []
            for order in orders:
                order_id = order.get("order_id")
                # 获取订单详情
                details = list(self.db.new_order_detail.find({"order_id": order_id}))
                order_info = {
                    "order_id": order_id,
                    "store_id": order.get("store_id"),
                    "status": order.get("status", "待付款"),
                    "create_time": order.get("create_time"),
                    "pay_time": order.get("pay_time"),
                    "ship_time": order.get("ship_time"),
                    "receive_time": order.get("receive_time"),
                    "books": []
                }
                for detail in details:
                    order_info["books"].append({
                        "book_id": detail.get("book_id"),
                        "count": detail.get("count"),
                        "price": detail.get("price")
                    })
                order_list.append(order_info)

            return 200, "ok", order_list

        except Exception as e:
            logging.error(f"Query order error: {e}")
            return 528, "{}".format(str(e)), []

    def cancel_order(self, user_id: str, order_id: str) -> (int, str):
        """取消订单"""
        try:
            order = self.db.new_order.find_one({"order_id": order_id})
            if order is None:
                return error.error_invalid_order_id(order_id)

            if order.get("user_id") != user_id:
                return error.error_authorization_fail()

            status = order.get("status", "待付款")
            # 只有待付款和待发货状态的订单可以取消
            if status not in ["待付款", "待发货"]:
                return 522, "订单状态不允许取消"

            # 如果已付款，需要退款
            if status == "待发货":
                # 计算退款金额
                order_details = self.db.new_order_detail.find({"order_id": order_id})
                total_price = 0
                for detail in order_details:
                    total_price += detail.get("count", 0) * detail.get("price", 0)

                # 获取卖家ID
                store_id = order.get("store_id")
                store_doc = self.db.user_store.find_one({"store_id": store_id})
                if store_doc:
                    seller_id = store_doc.get("user_id")
                    # 退款给买家
                    self.db.user.update_one(
                        {"user_id": user_id},
                        {"$inc": {"balance": total_price}}
                    )
                    # 从卖家扣除
                    self.db.user.update_one(
                        {"user_id": seller_id},
                        {"$inc": {"balance": -total_price}}
                    )

                # 恢复库存
                order_details = self.db.new_order_detail.find({"order_id": order_id})
                for detail in order_details:
                    book_id = detail.get("book_id")
                    count = detail.get("count", 0)
                    self.db.store.update_one(
                        {"store_id": store_id, "book_id": book_id},
                        {"$inc": {"stock_level": count}}
                    )

            # 更新订单状态为"已取消"
            self.db.new_order.update_one(
                {"order_id": order_id},
                {"$set": {"status": "已取消", "cancel_time": time.time()}}
            )

        except Exception as e:
            logging.error(f"Cancel order error: {e}")
            return 528, "{}".format(str(e))

        return 200, "ok"
