// SPDX-License-Identifier: GPL-2.0
#include <linux/module.h>
#include <linux/minmax.h>

/* Leave the guest kernel's own helper alone. */
#define rational_best_approximation demo_approximation
#include "rational.c"

static int __init demo_init(void)
{
	unsigned long num, den;

	pr_notice("ratio: target 5/4, numerator and denominator limited to 4\n");
	demo_approximation(5, 4, 4, 4, &num, &den);
	pr_notice("ratio: got %lu/%lu, expected 4/3\n", num, den);
	if (num == 4 && den == 3)
		pr_notice("ratio: PASS\n");
	else
		pr_notice("ratio: FAIL\n");
	return 0;
}

module_init(demo_init);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Bounded rational approximation regression test");
