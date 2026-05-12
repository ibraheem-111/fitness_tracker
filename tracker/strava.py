class StravaImporter:
    """
    Placeholder for the future Strava OAuth import path.

    The app already normalizes imported activities into a local run schema.
    A future direct sync implementation should fetch activities from Strava
    and hand each FIT stream or normalized activity payload to the same
    import service used by manual FIT uploads.
    """

    def sync(self):
        raise NotImplementedError("Direct Strava sync is planned but not implemented yet.")

