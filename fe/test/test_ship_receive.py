"""
测试发货和收货功能
"""
import pytest
import requests
from fe import conf


class TestShipReceive:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.url = conf.URL
        self.seller_id = "test_seller_sr"
        self.buyer_id = "test_buyer_sr"
        self.store_id = "test_store_sr"
        self.password = "test_password"
        self.book_id = "test_book_sr"
        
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
        
        # 买家下单
        order_resp = requests.post(
            f"{self.url}buyer/new_order",
            headers={"token": self.buyer_token},
            json={
                "user_id": self.buyer_id,
                "store_id": self.store_id,
                "books": [{"id": self.book_id, "count": 1}]
            }
        )
        self.order_id = order_resp.json().get("order_id")
        
        # 买家付款
        requests.post(
            f"{self.url}buyer/payment",
            json={
                "user_id": self.buyer_id,
                "order_id": self.order_id,
                "password": self.password
            }
        )
    
    def test_ship_order_success(self):
        """测试发货成功"""
        resp = requests.post(
            f"{self.url}seller/ship_order",
            headers={"token": self.seller_token},
            json={
                "user_id": self.seller_id,
                "store_id": self.store_id,
                "order_id": self.order_id
            }
        )
        assert resp.status_code == 200
        assert resp.json().get("message") == "ok"
    
    def test_ship_order_wrong_seller(self):
        """测试非店铺所有者发货失败"""
        # 创建另一个卖家
        other_seller = "other_seller_sr"
        requests.post(
            f"{self.url}auth/register",
            json={
                "user_id": other_seller,
                "password": self.password
            }
        )
        login_resp = requests.post(
            f"{self.url}auth/login",
            json={
                "user_id": other_seller,
                "password": self.password,
                "terminal": "terminal3"
            }
        )
        other_token = login_resp.json().get("token")
        
        resp = requests.post(
            f"{self.url}seller/ship_order",
            headers={"token": other_token},
            json={
                "user_id": other_seller,
                "store_id": self.store_id,
                "order_id": self.order_id
            }
        )
        assert resp.status_code == 401
    
    def test_receive_order_success(self):
        """测试收货成功"""
        # 先发货
        requests.post(
            f"{self.url}seller/ship_order",
            headers={"token": self.seller_token},
            json={
                "user_id": self.seller_id,
                "store_id": self.store_id,
                "order_id": self.order_id
            }
        )
        
        # 收货
        resp = requests.post(
            f"{self.url}buyer/receive_order",
            json={
                "user_id": self.buyer_id,
                "order_id": self.order_id
            }
        )
        assert resp.status_code == 200
        assert resp.json().get("message") == "ok"
    
    def test_receive_order_wrong_status(self):
        """测试订单状态不允许收货"""
        # 不发货直接收货
        resp = requests.post(
            f"{self.url}buyer/receive_order",
            json={
                "user_id": self.buyer_id,
                "order_id": self.order_id
            }
        )
        assert resp.status_code == 521

