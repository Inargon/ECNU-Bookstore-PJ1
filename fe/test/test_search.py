"""
测试搜索图书功能
"""
import pytest
import requests
from fe import conf


class TestSearch:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.url = conf.URL
        self.seller_id = "test_seller_search"
        self.store_id = "test_store_search"
        self.password = "test_password"
        
        # 注册卖家
        requests.post(
            f"{self.url}auth/register",
            json={
                "user_id": self.seller_id,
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
        self.token = login_resp.json().get("token")
        
        # 创建店铺
        requests.post(
            f"{self.url}seller/create_store",
            headers={"token": self.token},
            json={
                "user_id": self.seller_id,
                "store_id": self.store_id
            }
        )
    
    def test_search_all_books(self):
        """测试搜索所有图书"""
        resp = requests.post(
            f"{self.url}book/search",
            json={
                "keyword": "",
                "page": 1,
                "page_size": 10
            }
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "books" in data
        assert "total" in data
        assert "page" in data
    
    def test_search_by_keyword(self):
        """测试按关键词搜索"""
        resp = requests.post(
            f"{self.url}book/search",
            json={
                "keyword": "python",
                "page": 1,
                "page_size": 10
            }
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "books" in data
    
    def test_search_in_store(self):
        """测试在指定店铺搜索"""
        resp = requests.post(
            f"{self.url}book/search",
            json={
                "keyword": "",
                "store_id": self.store_id,
                "page": 1,
                "page_size": 10
            }
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "books" in data
    
    def test_search_pagination(self):
        """测试分页功能"""
        resp1 = requests.post(
            f"{self.url}book/search",
            json={
                "keyword": "",
                "page": 1,
                "page_size": 5
            }
        )
        resp2 = requests.post(
            f"{self.url}book/search",
            json={
                "keyword": "",
                "page": 2,
                "page_size": 5
            }
        )
        assert resp1.status_code == 200
        assert resp2.status_code == 200
        data1 = resp1.json()
        data2 = resp2.json()
        assert len(data1["books"]) <= 5
        assert len(data2["books"]) <= 5

