from src.classifier import classify


def test_confirmed_submissions():
    assert classify("x@indeed.com", "Indeed Application: Full Stack Developer") == ("confirmed", "Applied")
    assert classify("x@recooty.com", "Application Received - Thank You!") == ("confirmed", "Applied")
    assert classify("x@ti.com", "Your recent job application for Software Engineer - 25010951") == ("confirmed", "Applied")
    assert classify("x@myworkday.com", "Thank You for Your Application!") == ("confirmed", "Applied")
    assert classify("x@kekamail.com", "Application for Software Developer (AI) received, Thank you!") == ("confirmed", "Applied")


def test_incomplete():
    assert classify("x@indeed.com", "Complete your application: Backend Developer") == ("incomplete", "Incomplete")


def test_message():
    assert classify("x@company.com", "New Message from Acme - Engineer - Acme") == ("message", "Message")
    assert classify("donotreply@match.indeed.com", "Applied AI Engineer @ Ohmyweb") == ("message", "Message")


def test_bulk():
    assert classify("info@naukri.com", "You applied for 7 jobs on 13 Jun") == ("bulk", "Applied (bulk)")


def test_noise_is_dropped():
    assert classify("messages-noreply@linkedin.com", "45 profile views") is None
    assert classify("noreply@glassdoor.com", "Staff Application Engineer at ChargePoint and 10 more jobs") is None
    assert classify("invitations@linkedin.com", "Annya accepted your invitation") is None
    assert classify("x@em.linkedin.com", "Gaurang, thanks for checking us out") is None


def test_bulk_takes_priority_over_generic_applied():
    # "you applied for N jobs" must be bulk, not a plain confirmation.
    assert classify("info@naukri.com", "You applied for 3 jobs today")[0] == "bulk"
