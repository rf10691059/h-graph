"""
Geometry: 幾何学的Value Objects

座標、サイズ、矩形などの不変オブジェクトを定義する。
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class Point:
    """
    2次元座標を表すValue Object
    
    Attributes:
        x: X座標
        y: Y座標
    """
    x: float = 0.0
    y: float = 0.0
    
    def __add__(self, other: Point) -> Point:
        """ベクトル加算"""
        return Point(self.x + other.x, self.y + other.y)
    
    def __sub__(self, other: Point) -> Point:
        """ベクトル減算"""
        return Point(self.x - other.x, self.y - other.y)
    
    def __mul__(self, scalar: float) -> Point:
        """スカラー倍"""
        return Point(self.x * scalar, self.y * scalar)
    
    def __rmul__(self, scalar: float) -> Point:
        """スカラー倍（右からの乗算）"""
        return self.__mul__(scalar)
    
    def distance_to(self, other: Point) -> float:
        """他の点との距離を計算"""
        return ((self.x - other.x) ** 2 + (self.y - other.y) ** 2) ** 0.5
    
    def as_tuple(self) -> Tuple[float, float]:
        """タプルとして取得"""
        return (self.x, self.y)
    
    @classmethod
    def from_tuple(cls, t: Tuple[float, float]) -> Point:
        """タプルから生成"""
        return cls(x=t[0], y=t[1])
    
    @classmethod
    def origin(cls) -> Point:
        """原点を取得"""
        return cls(0.0, 0.0)


@dataclass(frozen=True)
class Size:
    """
    サイズ（幅と高さ）を表すValue Object
    
    Attributes:
        width: 幅
        height: 高さ
    """
    width: float = 0.0
    height: float = 0.0
    
    def __post_init__(self):
        """負のサイズを0に補正"""
        if self.width < 0 or self.height < 0:
            object.__setattr__(self, 'width', max(0.0, self.width))
            object.__setattr__(self, 'height', max(0.0, self.height))
    
    def area(self) -> float:
        """面積を計算"""
        return self.width * self.height
    
    def as_tuple(self) -> Tuple[float, float]:
        """タプルとして取得"""
        return (self.width, self.height)
    
    @classmethod
    def from_tuple(cls, t: Tuple[float, float]) -> Size:
        """タプルから生成"""
        return cls(width=t[0], height=t[1])
    
    @classmethod
    def zero(cls) -> Size:
        """ゼロサイズを取得"""
        return cls(0.0, 0.0)


@dataclass(frozen=True)
class Rect:
    """
    矩形を表すValue Object
    
    Attributes:
        origin: 左上の座標
        size: サイズ
    """
    origin: Point
    size: Size
    
    @property
    def x(self) -> float:
        """左端のX座標"""
        return self.origin.x
    
    @property
    def y(self) -> float:
        """上端のY座標"""
        return self.origin.y
    
    @property
    def width(self) -> float:
        """幅"""
        return self.size.width
    
    @property
    def height(self) -> float:
        """高さ"""
        return self.size.height
    
    @property
    def center(self) -> Point:
        """中心座標"""
        return Point(
            self.origin.x + self.size.width / 2,
            self.origin.y + self.size.height / 2
        )
    
    @property
    def top_left(self) -> Point:
        """左上座標"""
        return self.origin
    
    @property
    def top_right(self) -> Point:
        """右上座標"""
        return Point(self.origin.x + self.size.width, self.origin.y)
    
    @property
    def bottom_left(self) -> Point:
        """左下座標"""
        return Point(self.origin.x, self.origin.y + self.size.height)
    
    @property
    def bottom_right(self) -> Point:
        """右下座標"""
        return Point(self.origin.x + self.size.width, self.origin.y + self.size.height)
    
    def contains(self, point: Point) -> bool:
        """点が矩形内に含まれるかチェック"""
        return (
            self.origin.x <= point.x <= self.origin.x + self.size.width and
            self.origin.y <= point.y <= self.origin.y + self.size.height
        )
    
    def intersects(self, other: Rect) -> bool:
        """他の矩形と交差するかチェック"""
        return not (
            self.origin.x + self.size.width < other.origin.x or
            other.origin.x + other.size.width < self.origin.x or
            self.origin.y + self.size.height < other.origin.y or
            other.origin.y + other.size.height < self.origin.y
        )
    
    def union(self, other: Rect) -> Rect:
        """他の矩形との合併（包含矩形）を計算"""
        min_x = min(self.origin.x, other.origin.x)
        min_y = min(self.origin.y, other.origin.y)
        max_x = max(self.origin.x + self.size.width, other.origin.x + other.size.width)
        max_y = max(self.origin.y + self.size.height, other.origin.y + other.size.height)
        return Rect(
            origin=Point(min_x, min_y),
            size=Size(max_x - min_x, max_y - min_y)
        )
    
    @classmethod
    def from_points(cls, p1: Point, p2: Point) -> Rect:
        """2点から矩形を生成"""
        min_x = min(p1.x, p2.x)
        min_y = min(p1.y, p2.y)
        max_x = max(p1.x, p2.x)
        max_y = max(p1.y, p2.y)
        return cls(
            origin=Point(min_x, min_y),
            size=Size(max_x - min_x, max_y - min_y)
        )
    
    @classmethod
    def from_xywh(cls, x: float, y: float, width: float, height: float) -> Rect:
        """座標とサイズから矩形を生成"""
        return cls(origin=Point(x, y), size=Size(width, height))
