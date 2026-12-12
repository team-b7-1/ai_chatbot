all:
	@mkdir -p ./data
	@docker-compose up --build

clean :
	-@docker stop $$(docker ps -aq)
	-@docker rm $$(docker ps -aq)
	-@docker rmi $$(docker images -aq)
	-@docker volume rm $$(docker volume ls -q)
	-@docker-compose down
	-@docker image prune -af
	-@docker network prune -f
	-@docker network rm $$(docker network ls -q)


# clean :
# @docker stop $$(docker ps -aq);
# @docker rm $$(docker ps -aq);
# @docker volume rm $$(docker volume ls -q);
# @cd srcs && \
# docker-compose down && \
# docker image prune -af
# @docker network prune -f
fclean : clean

re : fclean all

.PHONY: all clean fclean re
