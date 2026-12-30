// SPDX-License-Identifier: MIT
#include <fcntl.h>
#include <sys/reboot.h>
#include <sys/syscall.h>
#include <unistd.h>

int main(void)
{
	int fd;

	if (getpid() != 1)
		return 1;
	fd = open("/demo_test.ko", O_RDONLY);

	if (fd >= 0)
		syscall(SYS_finit_module, fd, "", 0);
	reboot(RB_POWER_OFF);
	return 1;
}
