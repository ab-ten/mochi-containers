# zim_service/Makefile

export

SERVICE_NAME = zim_service
SERVICE_USER = zim_service
EARLY_STOP = No
NFS_GROUP_CHECK = No

ZIM_FILES_DIR = ${INSTALL_ROOT}/zim_files

KIWIX_PORT = 9011
OPENZIM_PORT = 9012

ZIM_DOWNLOAD_URLS = \
	https://download.kiwix.org/zim/wikipedia/wikipedia_ja_all_nopic_2026-06.zim \
	https://download.kiwix.org/zim/wikipedia/wikipedia_en_all_nopic_2026-06.zim

REPLACE_ADD_VAR = ZIM_FILES_DIR KIWIX_PORT OPENZIM_PORT

REPLACE_FILES_USER = ${SERVICE_PATH}/https_${SERVICE_NAME}.conf

-include Makefile.local

ifeq ($(shell id -u),0)

.PHONY: pre-build-root

pre-build-root:
	install -d -m 0755 \
		-o ${SERVICE_USER} -g ${SERVICE_GROUP} \
		"${ZIM_FILES_DIR}"

endif

.PHONY: post-build-user

post-build-user:
	./scripts/download-zim.sh \
		"${ZIM_FILES_DIR}" ${ZIM_DOWNLOAD_URLS}

env-files-user: ${SERVICE_PATH}/${SERVICE_NAME}.env-user

include ../mk/services.mk
