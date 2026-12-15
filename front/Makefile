all:
	docker compose up --build -d

web linux windows macos android ios:
	@bash builder/build.sh $@

clean:
	docker compose down

fclean:
	docker compose down --volumes

re: clean
	$(MAKE) all

.PHONY: all web linux windows macos android ios clean fclean re
