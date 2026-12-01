import argparse

from .app import App


def main() -> None:
    parser = argparse.ArgumentParser(prog="aoc", description="Advent of Code — terminal gamificado")
    parser.add_argument("--year", type=int, help="ano do evento (padrão: o mais recente)")
    args = parser.parse_args()
    App(year=args.year).run()


if __name__ == "__main__":
    main()
