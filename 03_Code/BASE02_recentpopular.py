"""BASE02 - RecentPopular: the same count restricted to the last training year, FY2023."""
from BASE01_mostpopular import main

if __name__ == "__main__":
    main("BASE02", __file__, "RecentPopular", (2023,))
