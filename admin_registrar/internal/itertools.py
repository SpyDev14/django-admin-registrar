from typing import Iterable, Any

def compare_iterables(left: Iterable[Any], right: Iterable[Any]) -> bool:
	left_iterator = iter(left)
	right_iterator = iter(right)

	left_stopped = False
	right_stopped = False

	while True:
		try: curr_left = next(left_iterator)
		except StopIteration:
			left_stopped = True
		try: curr_right = next(right_iterator)
		except StopIteration:
			right_stopped = True

		if right_stopped != left_stopped:
			return False
		if right_stopped and left_stopped:
			return True

		if curr_left != curr_right:
			return False
