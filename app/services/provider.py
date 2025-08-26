import httpx
from ..config import settings
class ProviderError(Exception): ...
class ExternalProvider:
    def __init__(self):
        self.base=settings.alfaore_api_base.rstrip('/') if settings.alfaore_api_base else ""
        self.token=settings.alfaore_api_token
    async def create_order(self, *, category:str, product_code:str, identifier:str)->str:
        if not self.base or not self.token:
            return await MockProvider().create_order(category=category, product_code=product_code, identifier=identifier)
        headers={"Authorization": f"Bearer {self.token}"}
        payload={"category":category,"product_code":product_code,"identifier":identifier}
        url=f"{self.base}/api/orders/create"  # عدله حسب مزودك
        async with httpx.AsyncClient(timeout=30) as client:
            r=await client.post(url, json=payload, headers=headers)
            if r.status_code>=300: raise ProviderError(f"HTTP {r.status_code}: {r.text}")
            data=r.json(); ext=str(data.get("order_id") or data.get("id") or "0")
            if ext=="0": raise ProviderError(f"Unexpected response: {data}")
            return ext
class MockProvider:
    async def create_order(self, *, category:str, product_code:str, identifier:str)->str:
        return f"MOCK-{category}-{product_code}-{identifier}"
