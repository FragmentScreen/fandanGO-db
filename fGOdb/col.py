class TableCol:
    def __init__(self, name: str, type: str, nullable: bool):
        self._name = name
        self._nullable = nullable
        self._type = type

    @property
    def name(self) -> str:
        return self._name

    @property
    def type(self) -> str:
        return self._type

    @property
    def nullable(self) -> bool:
        return self._nullable

    def __str__(self):
        return f"{self.name} {self.type}" + (" NOT NULL" if not self._nullable else "")

