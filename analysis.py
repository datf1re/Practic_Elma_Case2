
from collections import Counter

import pandas as pd


REQUIRED_COLUMNS = [
    "EventId",
    "ProcessInstanceId",
    "EventIndex",
    "ActivityId",
    "ActivityName",
    "EventType",
    "Timestamp",
    "TaskId",
    "UserId",
    "Role",
    "Result",
    "Amount",
    "TemplateVersion",
]


def load_events(file_path="students.csv"):
    """Загружает события и сортирует их внутри каждого процесса."""
    df = pd.read_csv(
        file_path,
        encoding="utf-8-sig",
        dtype={
            "EventId": "string",
            "ProcessInstanceId": "string",
            "ActivityId": "string",
            "ActivityName": "string",
            "EventType": "string",
            "TaskId": "string",
            "UserId": "string",
        },
    )

    missing_columns = [
        column for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"В CSV отсутствуют обязательные столбцы: {missing_columns}"
        )

    df["EventIndex"] = pd.to_numeric(
        df["EventIndex"], errors="raise"
    )

    df["Timestamp"] = pd.to_datetime(
        df["Timestamp"], errors="raise", utc=True
    )

    df = df.sort_values(
        ["ProcessInstanceId", "EventIndex"]
    ).reset_index(drop=True)

    return df


def audit_events(df):
    """Проверяет целостность и структуру журнала событий."""
    errors = []

    stats = {
        "Всего записей": len(df),
        "Всего экземпляров": df["ProcessInstanceId"].nunique(),
        "Количество столбцов": len(df.columns),
        "Уникальных EventId": df["EventId"].nunique(),
        "Уникальных активностей": df["ActivityName"].nunique(),
        "Повторных EventId": int(df["EventId"].duplicated().sum()),
        "Повторных индексов внутри экземпляров": int(
            df.duplicated(
                subset=["ProcessInstanceId", "EventIndex"]
            ).sum()
        ),
    }

    event_type_counts = df["EventType"].value_counts().to_dict()

    for event_type, count in event_type_counts.items():
        stats[f"Событий {event_type}"] = int(count)

    if df["EventId"].duplicated().any():
        errors.append("Обнаружены повторные EventId.")

    if df.duplicated(
        subset=["ProcessInstanceId", "EventIndex"]
    ).any():
        errors.append("Обнаружены повторные EventIndex внутри экземпляров.")

    if df["ProcessInstanceId"].isna().any():
        errors.append("Обнаружены записи без ProcessInstanceId.")

    if df["ActivityName"].isna().any():
        errors.append("Обнаружены записи без ActivityName.")

    if df["EventIndex"].isna().any():
        errors.append("Обнаружены записи без EventIndex.")

    for process_id, case in df.groupby("ProcessInstanceId", sort=False):
        case = case.sort_values("EventIndex")

        event_types = case["EventType"].tolist()
        indexes = case["EventIndex"].tolist()
        timestamps = case["Timestamp"].tolist()

        if event_types.count("process_started") != 1:
            errors.append(
                f"{process_id}: должно быть ровно одно событие process_started."
            )

        if event_types.count("process_completed") != 1:
            errors.append(
                f"{process_id}: должно быть ровно одно событие process_completed."
            )

        if event_types and event_types[0] != "process_started":
            errors.append(
                f"{process_id}: процесс начинается не с process_started."
            )

        if event_types and event_types[-1] != "process_completed":
            errors.append(
                f"{process_id}: процесс заканчивается не с process_completed."
            )

        if indexes != list(range(1, len(indexes) + 1)):
            errors.append(
                f"{process_id}: EventIndex не образует последовательность от 1."
            )

        if timestamps != sorted(timestamps):
            errors.append(
                f"{process_id}: временные метки идут не по порядку."
            )

    activity_mapping = (
        df.groupby("ActivityId")["ActivityName"].nunique()
    )

    if (activity_mapping > 1).any():
        errors.append(
            "Один ActivityId соответствует нескольким ActivityName."
        )

    return stats, errors


def extract_case_routes(df):
    """Извлекает полные маршруты процессов."""
    routes = {}

    for process_id, case in df.groupby("ProcessInstanceId", sort=False):
        case = case.sort_values("EventIndex")
        routes[process_id] = case["ActivityName"].tolist()

    return routes


def analyze_variants(routes):
    """Считает частоты полных вариантов процесса."""
    route_counts = Counter(
        tuple(route) for route in routes.values()
    )

    total_cases = len(routes)

    rows = []

    sorted_variants = sorted(
        route_counts.items(),
        key=lambda item: (-item[1], item[0])
    )

    for index, (route, count) in enumerate(sorted_variants, start=1):
        rows.append({
            "Variant": f"V{index:03d}",
            "Route": " > ".join(route),
            "NumberOfCases": count,
            "Share": count / total_cases if total_cases else 0,
        })

    return pd.DataFrame(
        rows,
        columns=["Variant", "Route", "NumberOfCases", "Share"]
    )


def extract_activity_sequences(df):
    """
    Извлекает полные последовательности ActivityName,
    включая начало и завершение процесса.
    """
    sequences = {}

    for process_id, case in df.groupby("ProcessInstanceId", sort=False):
        case = case.sort_values("EventIndex")
        sequences[process_id] = case["ActivityName"].tolist()

    return sequences


def extract_task_sequences(df):
    """Извлекает только последовательности выполненных человеческих задач."""
    task_events = df[df["EventType"] == "task_completed"]

    sequences = {}

    for process_id, case in task_events.groupby(
        "ProcessInstanceId", sort=False
    ):
        case = case.sort_values("EventIndex")
        sequences[process_id] = case["ActivityName"].tolist()

    return sequences


def analyze_transitions(sequences):
    """Считает непосредственные переходы между соседними активностями."""
    transition_occurrences = Counter()
    transition_cases = Counter()

    for process_id, sequence in sequences.items():
        case_transitions = set()

        for source, target in zip(sequence, sequence[1:]):
            pair = (source, target)
            transition_occurrences[pair] += 1
            case_transitions.add(pair)

        for pair in case_transitions:
            transition_cases[pair] += 1

    rows = []

    for (source, target), occurrences in transition_occurrences.items():
        rows.append({
            "SourceActivity": source,
            "TargetActivity": target,
            "Occurrences": occurrences,
            "NumberOfCases": transition_cases[(source, target)],
        })

    result = pd.DataFrame(
        rows,
        columns=[
            "SourceActivity",
            "TargetActivity",
            "Occurrences",
            "NumberOfCases",
        ]
    )

    if not result.empty:
        result = result.sort_values(
            ["SourceActivity", "TargetActivity"]
        ).reset_index(drop=True)

    return result


def analyze_activity_presence(df):
    """Считает количество процессов, в которых встречалась каждая задача."""
    task_events = df[df["EventType"] == "task_completed"]

    total_cases = df["ProcessInstanceId"].nunique()

    presence = (
        task_events.groupby("ActivityName")["ProcessInstanceId"]
        .nunique()
        .reset_index(name="NumberOfCases")
    )

    presence["Share"] = (
        presence["NumberOfCases"] / total_cases
        if total_cases else 0
    )

    return presence.sort_values(
        "NumberOfCases", ascending=False
    ).reset_index(drop=True)


def analyze_repetitions(task_sequences):
    """Находит повторные выполнения человеческих задач."""
    activity_case_counts = Counter()
    activity_extra_executions = Counter()
    cases_with_repetitions = set()

    for process_id, sequence in task_sequences.items():
        counts = Counter(sequence)

        for activity, count in counts.items():
            if count > 1:
                activity_case_counts[activity] += 1
                activity_extra_executions[activity] += count - 1
                cases_with_repetitions.add(process_id)

    rows = []

    for activity in activity_case_counts:
        rows.append({
            "ActivityName": activity,
            "Cases": activity_case_counts[activity],
            "TotalAdditionalExecutions": activity_extra_executions[activity],
        })

    result = pd.DataFrame(
        rows,
        columns=[
            "ActivityName",
            "Cases",
            "TotalAdditionalExecutions",
        ]
    )

    if not result.empty:
        result = result.sort_values(
            "Cases", ascending=False
        ).reset_index(drop=True)

    return result, len(cases_with_repetitions)


def analyze_start_end(df):
    """Считает варианты начала и завершения процесса."""
    starts = (
        df[df["EventType"] == "process_started"]["ActivityName"]
        .value_counts()
        .rename_axis("ActivityName")
        .reset_index(name="NumberOfCases")
    )

    ends = (
        df[df["EventType"] == "process_completed"]["ActivityName"]
        .value_counts()
        .rename_axis("ActivityName")
        .reset_index(name="NumberOfCases")
    )

    return starts, ends


def analyze_branching(transitions):
    """Находит активности с несколькими наблюдаемыми продолжениями."""
    if transitions.empty:
        return pd.DataFrame(
            columns=["SourceActivity", "DifferentTargets", "Targets"]
        )

    branching = (
        transitions.groupby("SourceActivity")
        .agg(
            DifferentTargets=("TargetActivity", "nunique"),
            Targets=(
                "TargetActivity",
                lambda values: ", ".join(sorted(set(values)))
            ),
        )
        .reset_index()
    )

    branching = branching[
        branching["DifferentTargets"] > 1
    ].sort_values(
        "DifferentTargets", ascending=False
    ).reset_index(drop=True)

    return branching
