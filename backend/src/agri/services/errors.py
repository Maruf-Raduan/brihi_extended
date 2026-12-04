class NotFound(Exception):
    pass


class Unprocessable(Exception):
    """Input/state is not enough to give advice; the message says what is missing."""
