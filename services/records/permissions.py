ALL: frozenset[str] = frozenset({
    "incident.create",
    "session.create",
    "incident.edit",
    "student.view",
    "students.manage",  # add students
    "student.background",  # write the personal background in a student's file
    "assessment.review",
    "steps.record",
    "plan.create",
    "alerts.manage",    # owns the alerts area and decides who else sees it
    "alerts.red_flag",  # gets red flags at once (outside the area: at the top of the review queue)
    "roles.manage",
    "school.manage",   # upload, replace and remove the school regulations
})
