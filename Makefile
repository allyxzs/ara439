.PHONY: demo scan serve grafico testes ajuda

demo:
	PYTHONDONTWRITEBYTECODE=1 ./bin/ara439 demo

scan:
	PYTHONDONTWRITEBYTECODE=1 ./bin/ara439 scan $(PASTA)

serve:
	PYTHONDONTWRITEBYTECODE=1 ./bin/ara439 serve

grafico:
	PYTHONDONTWRITEBYTECODE=1 ./bin/ara439 grafico

testes:
	PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v

ajuda:
	./bin/ara439 help
