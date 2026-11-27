

from typing import Generic, Protocol, Sequence, TypeAlias, TypeVar
from collections.abc import Set


_T = TypeVar('_T')
OneOrSequence: TypeAlias = _T | Sequence[_T]

def one_or_seq_to_seq(T: type[_T], one_or_seq: OneOrSequence[_T]) -> Sequence[_T]:
	if isinstance(one_or_seq, T):
		return (one_or_seq,)
	return one_or_seq # type: ignore[reportReturnType]

ReadOnlySet: TypeAlias = Set

class Comparable(Generic[_T], Protocol):
	def __eq__(self, value: _T) -> bool: ...
	def __gt__(self, other: _T) -> bool: ...

	def __lt__(self, other) -> bool:
		return not self >= other

	def __ge__(self, other) -> bool:
		self > other or self == other

	def __le__(self, other) -> bool:
		self < other or self == other
