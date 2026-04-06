"""
Producer entry point.
Starts all 6 async workers concurrently inside a single process.
"""
import asyncio
import os
import sys

BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")


async def main() -> None:
    # Import here so module-level prints happen after startup banner
    from workers.generator import run as generator
    from workers.parser    import run as parser
    from workers.enricher  import run as enricher
    from workers.validator import run as validator
    from workers.matcher   import run as matcher
    from workers.router    import run as router

    print("=" * 50)
    print("  Fainance Automation — Producer")
    print(f"  Kafka: {BOOTSTRAP}")
    print("=" * 50)

    await asyncio.gather(
        generator(BOOTSTRAP),
        parser(BOOTSTRAP),
        enricher(BOOTSTRAP),
        validator(BOOTSTRAP),
        matcher(BOOTSTRAP),
        router(BOOTSTRAP),
        return_exceptions=True,
    )


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[main] shutting down")
        sys.exit(0)
