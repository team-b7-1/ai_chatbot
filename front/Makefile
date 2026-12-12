.DEFAULT_GOAL := all

all:
	docker compose up --build -d

clean:
	docker compose down

fclean:
	docker compose down --volumes

re: clean
	$(MAKE) all

.PHONY: all clean fclean re
