"""
测试订单查询和取消功能
"""
import pytest
import requests
import time
from fe import conf


class TestOrderQueryCancel:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.url = conf.URL
        self.seller_id = "test_seller_oqc"
        self.buyer_id = "test_buyer_oqc"
        self.store_id = "test_store_oqc"
        self.password = "test_password"
        self.book_id = "test_book_oqc"
        
        # 注册卖家
        requests.post(
            f"{self.url}auth/register",
            json={
                "user_id": self.seller_id,
                "password": self.password
            }
        )
        
        # 注册买家
        requests.post(
            f"{self.url}auth/register",
            json={
                "user_id": self.buyer_id,
                "password": self.password
            }
        )
        
        # 卖家登录
        login_resp = requests.post(
            f"{self.url}auth/login",
            json={
                "user_id": self.seller_id,
                "password": self.password,
                "terminal": "terminal1"
            }
        )
        self.seller_token = login_resp.json().get("token")
        
        # 买家登录
        login_resp = requests.post(
            f"{self.url}auth/login",
            json={
                "user_id": self.buyer_id,
                "password": self.password,
                "terminal": "terminal2"
            }
        )
        self.buyer_token = login_resp.json().get("token")
        
        # 创建店铺
        requests.post(
            f"{self.url}seller/create_store",
            headers={"token": self.seller_token},
            json={
                "user_id": self.seller_id,
                "store_id": self.store_id
            }
        )
        
        # 添加图书
        requests.post(
            f"{self.url}seller/add_book",
            headers={"token": self.seller_token},
            json={
                "user_id": self.seller_id,
                "store_id": self.store_id,
                "book_info": {
                    "id": self.book_id,
                    "title": "Test Book",
                    "author": "Test Author",
                    "price": 1000
                },
                "stock_level": 100
            }
        )
        
        # 买家充值
        requests.post(
            f"{self.url}buyer/add_funds",
            json={
                "user_id": self.buyer_id,
                "password": self.password,
                "add_value": 100000
            }
        )
    
    def test_query_order_empty(self):
        """测试查询空订单列表"""
        resp = requests.post(
            f"{self.url}buyer/query_order",
            json={
                "user_id": self.buyer_id
            }
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "orders" in data
        assert isinstance(data["orders"], list)
    
    def test_query_order_with_orders(self):
        """测试查询有订单的列表"""
        # 下单
        order_resp = requests.post(
            f"{self.url}buyer/new_order",
            headers={"token": self.buyer_token},
            json={
                "user_id": self.buyer_id,
                "store_id": self.store_id,
                "books": [{"id": self.book_id, "count": 1}]
            }
        )
        order_id = order_resp.json().get("order_id")
        
        # 查询订单
        resp = requests.post(
            f"{self.url}buyer/query_order",
            json={
                "user_id": self.buyer_id
            }
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "orders" in data
        assert len(data["orders"]) > 0
        # 检查订单信息
        order = data["orders"][0]
        assert "order_id" in order
        assert "status" in order
        assert "books" in order
    
    def test_cancel_order_before_payment(self):
        """测试取消未付款订单"""
        # 下单
        order_resp = requests.post(
            f"{self.url}buyer/new_order",
            headers={"token": self.buyer_token},
            json={
                "user_id": self.buyer_id,
                "store_id": self.store_id,
                "books": [{"id": self.book_id, "count": 1}]
            }
        )
        order_id = order_resp.json().get("order_id")
        
        # 取消订单
        resp = requests.post(
            f"{self.url}buyer/cancel_order",
            json={
                "user_id": self.buyer_id,
                "order_id": order_id
            }
        )
        assert resp.status_code == 200
        assert resp.json().get("message") == "ok"
        
        # 验证订单状态
        query_resp = requests.post(
            f"{self.url}buyer/query_order",
            json={
                "user_id": self.buyer_id
            }
        )
        orders = query_resp.json().get("orders", [])
        canceled_order = next((o for o in orders if o["order_id"] == order_id), None)
        assert canceled_order is not None
        assert canceled_order["status"] == "已取消"
    
    def test_cancel_order_after_payment(self):
        """测试取消已付款订单（应退款）"""
        # 下单
        order_resp = requests.post(
            f"{self.url}buyer/new_order",
            headers={"token": self.buyer_token},
            json={
                "user_id": self.buyer_id,
                "store_id": self.store_id,
                "books": [{"id": self.book_id, "count": 1}]
            }
        )
        order_id = order_resp.json().get("order_id")
        
        # 付款
        requests.post(
            f"{self.url}buyer/payment",
            json={
                "user_id": self.buyer_id,
                "order_id": order_id,
                "password": self.password
            }
        )
        
        # 获取付款前余额
        query_resp = requests.post(
            f"{self.url}buyer/query_order",
            json={
                "user_id": self.buyer_id
            }
        )
        
        # 取消订单
        resp = requests.post(
            f"{self.url}buyer/cancel_order",
            json={
                "user_id": self.buyer_id,
                "order_id": order_id
            }
        )
        assert resp.status_code == 200
        assert resp.json().get("message") == "ok"
        
        # 验证订单状态
        query_resp = requests.post(
            f"{self.url}buyer/query_order",
            json={
                "user_id": self.buyer_id
            }
        )
        orders = query_resp.json().get("orders", [])
        canceled_order = next((o for o in orders if o["order_id"] == order_id), None)
        assert canceled_order is not None
        assert canceled_order["status"] == "已取消"
    
    def test_cancel_order_wrong_user(self):
        """测试非订单所有者取消订单失败"""
        # 创建另一个买家
        other_buyer = "other_buyer_oqc"
        requests.post(
            f"{self.url}auth/register",
            json={
                "user_id": other_buyer,
                "password": self.password
            }
        )
        
        # 下单
        order_resp = requests.post(
            f"{self.url}buyer/new_order",
            headers={"token": self.buyer_token},
            json={
                "user_id": self.buyer_id,
                "store_id": self.store_id,
                "books": [{"id": self.book_id, "count": 1}]
            }
        )
        order_id = order_resp.json().get("order_id")
        
        # 其他用户尝试取消
        resp = requests.post(
            f"{self.url}buyer/cancel_order",
            json={
                "user_id": other_buyer,
                "order_id": order_id
            }
        )
        assert resp.status_code == 401

