- In one sentence: what did `as_completed` make visible that `gather` hides?
    as_completed exposes real-time completion timing by yielding results the instant each finishes (ignoring input order), while gather hides individual finish times by waiting for all tasks to finish before returning a single list in input order.

- In one sentence: when would you reach for `gather`, and when for `as_completed`?
    Reach for gather when you need all results together in input order before moving forward, and reach for as_completed when you want to stream and process results immediately as each task finishes.

