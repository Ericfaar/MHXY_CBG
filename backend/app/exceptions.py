"""
自定义异常处理
"""
from typing import Optional


class MHXYException(Exception):
    """系统基础异常"""
    def __init__(self, message: str, code: str = "UNKNOWN", detail: Optional[dict] = None):
        self.message = message
        self.code = code
        self.detail = detail or {}
        super().__init__(message)


class DataCollectionError(MHXYException):
    """数据采集异常"""
    def __init__(self, message: str, server: str = "", detail: Optional[dict] = None):
        super().__init__(message, code="COLLECTION_ERROR", detail={"server": server, **(detail or {})})


class RateLimitError(MHXYException):
    """请求限流异常"""
    def __init__(self, message: str = "请求过于频繁，请稍后重试", retry_after: int = 60):
        super().__init__(message, code="RATE_LIMITED", detail={"retry_after": retry_after})


class ParseError(MHXYException):
    """数据解析异常"""
    def __init__(self, message: str, raw_data: str = ""):
        super().__init__(message, code="PARSE_ERROR", detail={"raw_data": raw_data[:200]})


class ValuationError(MHXYException):
    """估价异常"""
    def __init__(self, message: str, item_id: str = ""):
        super().__init__(message, code="VALUATION_ERROR", detail={"item_id": item_id})


class BargainError(MHXYException):
    """还价异常"""
    def __init__(self, message: str, item_id: str = "", round_num: int = 0):
        super().__init__(message, code="BARGAIN_ERROR", detail={"item_id": item_id, "round": round_num})


class LotteryError(MHXYException):
    """抽签异常"""
    def __init__(self, message: str, item_id: str = ""):
        super().__init__(message, code="LOTTERY_ERROR", detail={"item_id": item_id})


class DatabaseError(MHXYException):
    """数据库异常"""
    def __init__(self, message: str, detail: Optional[dict] = None):
        super().__init__(message, code="DATABASE_ERROR", detail=detail)