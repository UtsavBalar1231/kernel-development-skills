# One patch, from failure to proof

## 0:00 The divider

A serial port runs a little fast. How do you trace that back to a kernel patch? Start with the clock divider. Say we want a ratio of five to four. Both fields can hold values up to four. Five won't fit. So which fraction gets us closest?

## 0:25 The revision

In Kernel Field Guide, start by pinning the revision. Compare the Linux patch with its parent. We can narrow our search to a small helper in the math library. It chooses a fraction within those limits.

## 0:45 The review

Ask your agent to review that change. One reviewer can follow the calculation here. Read the loop and check what happens when the next fraction exceeds the limit. The old code settles for one over one. But four thirds is closer to five quarters. The patch checks that extra candidate before returning.

## 1:15 The experiment

Now let's test it. Keep the input and the limits identical. Run the same check against both versions of the helper. First we check that the module ran. Then compare the answer with four thirds. The old version misses. The patched version gets it right. The verification tool pairs those runs and counts matching failures. We can inspect the original logs if we need more detail. For this case, the arithmetic checks out.

## 1:55 The control

Now watch what happens if we lose the evidence that the calculation ran. Even a clean exit leaves us with an invalid test. That's a useful result. It tells us to fix the experiment before we draw a conclusion.

## 2:15 The handoff

We still have a question for the bench. What's the actual baud rate on the serial port? Pass along the revision, the result, that open question. The next engineer can pick up right there.

## 2:40 Installation

Install Kernel Field Guide, open your kernel tree, and start with the change you're working on.
