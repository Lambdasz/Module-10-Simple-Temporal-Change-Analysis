"""Utilitas Pemrograman Fungsional murni untuk Module 10 (tanpa mutasi & side-effect)."""

from dataclasses import dataclass
from functools import reduce
from typing import Any, Callable, Generic, Mapping, Optional, Sequence, Tuple, TypeVar

T = TypeVar("T")
U = TypeVar("U")
E = TypeVar("E")


@dataclass(frozen=True)
class Result(Generic[T, E]):
    """
    Algebraic Data Type (Either / Result monad) untuk penanganan galat fungsional
    tanpa melempar exception tak terkontrol ke lapisan UI/integrasi.
    """

    is_ok: bool
    value: Optional[T] = None
    error: Optional[E] = None
    error_code: Optional[str] = None

    def map(self, fn: Callable[[T], U]) -> "Result[U, E]":
        if not self.is_ok:
            return Result(is_ok=False, error=self.error, error_code=self.error_code)
        return ok(fn(self.value))  # type: ignore[arg-type]

    def bind(self, fn: Callable[[T], "Result[U, E]"]) -> "Result[U, E]":
        if not self.is_ok:
            return Result(is_ok=False, error=self.error, error_code=self.error_code)
        return fn(self.value)  # type: ignore[arg-type]

    def unwrap_or(self, default: T) -> T:
        return self.value if self.is_ok else default  # type: ignore[return-value]

    def to_dict(self) -> dict:
        if self.is_ok:
            return {"ok": True, "data": self.value, "error": None}
        return {
            "ok": False,
            "data": None,
            "error": {"code": self.error_code or "ERROR", "message": str(self.error)},
        }


def ok(value: T) -> Result[T, Any]:
    """Konstruktor murni untuk Result berhasil."""
    return Result(is_ok=True, value=value)


def err(error: E, code: str = "VALIDATION_ERROR") -> Result[Any, E]:
    """Konstruktor murni untuk Result gagal."""
    return Result(is_ok=False, error=error, error_code=code)


def pipe(value: Any, *functions: Callable[[Any], Any]) -> Any:
    """Komposisi fungsi kiri-ke-kanan: pipe(x, f, g) == g(f(x))."""
    return reduce(lambda acc, fn: fn(acc), functions, value)


def compose(*functions: Callable[[Any], Any]) -> Callable[[Any], Any]:
    """Komposisi matematis kanan-ke-kiri: compose(f, g)(x) == f(g(x))."""
    return lambda value: reduce(lambda acc, fn: fn(acc), reversed(functions), value)


def consecutive_pairs(items: Sequence[T]) -> Tuple[Tuple[T, T], ...]:
    """
    Fungsi rekursif murni untuk membentuk pasangan berurutan (t0, t1), (t1, t2), ...
    digunakan pada analisis temporal multi-sesi (>2 sesi).
    """
    seq = tuple(items)
    if len(seq) < 2:
        return ()
    return ((seq[0], seq[1]),) + consecutive_pairs(seq[1:])


def freeze_mapping(data: Optional[Mapping[str, Any]]) -> Tuple[Tuple[str, Any], ...]:
    """Konversi mapping menjadi tuple pasangan terurut yang 100% immutable."""
    if not data:
        return ()
    return tuple(sorted(data.items(), key=lambda kv: str(kv[0])))


def safe_call(
    fn: Callable[..., T],
    *args: Any,
    error_code: str = "PROCESSING_ERROR",
    **kwargs: Any,
) -> Result[T, str]:
    """Membungkus pemanggilan fungsi ke dalam Result agar error tertangani secara fungsional."""
    try:
        return ok(fn(*args, **kwargs))
    except (TypeError, ValueError, KeyError) as exc:
        return err(str(exc), code=error_code)
