
from analysis import (
    load_events,
    audit_events,
    extract_case_routes,
    analyze_variants,
    extract_activity_sequences,
    extract_task_sequences,
    analyze_transitions,
    analyze_activity_presence,
    analyze_repetitions,
    analyze_start_end,
    analyze_branching,
)


def main():
    # 1. Загрузка данных
    df = load_events("students.csv")

    print("=" * 60)
    print("ПРОВЕРКА ИСХОДНЫХ ДАННЫХ")
    print("=" * 60)

    # 2. Проверка качества данных
    stats, errors = audit_events(df)

    for name, value in stats.items():
        print(f"{name}: {value}")

    if errors:
        print("\nОбнаружены ошибки:")
        for error in errors:
            print("-", error)

        raise SystemExit(
            "\nАнализ остановлен: сначала необходимо разобраться с ошибками."
        )

    print("\nВсе проверки пройдены.")

    # 3. Полные варианты процесса
    routes = extract_case_routes(df)
    variants = analyze_variants(routes)

    variants.to_csv(
        "variants.csv",
        index=False,
        encoding="utf-8-sig"
    )

    print("\n" + "=" * 60)
    print("ПОЛНЫЕ ВАРИАНТЫ ПРОЦЕССА")
    print("=" * 60)
    print(variants.to_string(index=False))

    print(
        f"\nКоличество вариантов: {len(variants)}"
    )
    print(
        f"Сумма количества процессов: {variants['NumberOfCases'].sum()}"
    )
    print(
        f"Сумма долей: {variants['Share'].sum():.3f}"
    )

    # 4. Последовательности всех активностей, включая начало и завершение
    activity_sequences = extract_activity_sequences(df)

    # 5. Последовательности только человеческих задач
    task_sequences = extract_task_sequences(df)

    # 6. Переходы по полным последовательностям
    transitions = analyze_transitions(activity_sequences)

    transitions.to_csv(
        "transition_analysis.csv",
        index=False,
        encoding="utf-8-sig"
    )

    # Файл для сдачи: только уникальные пары переходов
    student_transitions = transitions[
        ["SourceActivity", "TargetActivity"]
    ]

    student_transitions.to_csv(
        "student_transitions.csv",
        index=False,
        encoding="utf-8-sig"
    )

    print("\n" + "=" * 60)
    print("ПЕРЕХОДЫ МЕЖДУ АКТИВНОСТЯМИ")
    print("=" * 60)
    print(transitions.to_string(index=False))

    # 7. Присутствие человеческих задач в процессах
    presence = analyze_activity_presence(df)

    presence.to_csv(
        "activity_presence.csv",
        index=False,
        encoding="utf-8-sig"
    )

    print("\n" + "=" * 60)
    print("ПРИСУТСТВИЕ ЗАДАЧ В ПРОЦЕССАХ")
    print("=" * 60)
    print(presence.to_string(index=False))

    # 8. Повторные выполнения человеческих задач
    repetitions, cases_with_repetitions = analyze_repetitions(
        task_sequences
    )

    repetitions.to_csv(
        "repeated_activities.csv",
        index=False,
        encoding="utf-8-sig"
    )

    print("\n" + "=" * 60)
    print("ПОВТОРНЫЕ ВЫПОЛНЕНИЯ")
    print("=" * 60)
    print(repetitions.to_string(index=False))
    print(
        f"\nПроцессов с повторениями: {cases_with_repetitions}"
    )

    # 9. Начала и окончания процесса
    starts, ends = analyze_start_end(df)

    print("\n" + "=" * 60)
    print("НАЧАЛА ПРОЦЕССА")
    print("=" * 60)
    print(starts.to_string(index=False))

    print("\n" + "=" * 60)
    print("ОКОНЧАНИЯ ПРОЦЕССА")
    print("=" * 60)
    print(ends.to_string(index=False))

    # 10. Разветвления
    branching = analyze_branching(transitions)

    print("\n" + "=" * 60)
    print("АКТИВНОСТИ С НЕСКОЛЬКИМИ ПРОДОЛЖЕНИЯМИ")
    print("=" * 60)

    if branching.empty:
        print("Разветвлений не обнаружено.")
    else:
        print(branching.to_string(index=False))

    print("\n" + "=" * 60)
    print("АНАЛИЗ ЗАВЕРШЕН")
    print("=" * 60)
    print("Созданы файлы:")
    print("- variants.csv")
    print("- student_transitions.csv")
    print("- transition_analysis.csv")
    print("- activity_presence.csv")
    print("- repeated_activities.csv")


if __name__ == "__main__":
    main()
