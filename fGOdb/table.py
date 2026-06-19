from .col import TableCol

class Table:
    def __init__(self, name: str, cols: list[TableCol]):
        self._name = name
        self._cols = cols

    @property
    def name(self) -> str:
        return self._name

    @property
    def cols(self) -> list[TableCol]:
        return self._cols