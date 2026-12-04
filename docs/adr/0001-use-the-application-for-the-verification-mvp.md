# Use the application for the verification MVP

The MVP centers on uploading trade documents and verifying them end to end. This workflow runs in the normal web application through its own pages and API endpoints, so the path demonstrated with synthetic inputs is the same one a user follows. The existing `/demo` route tree uses separate fixture state and is outside the MVP application flow.

The first workflow covers a company sea import with French or English native PDFs for domiciliation, a draft bill of lading, a commercial invoice, and a packing list. The reviewer selects the document type at upload. The application extracts fields from PDF text and layout, shows the source page, and runs checks on verified or reviewer-confirmed values. The user can confirm uncertain values or upload corrected versions, and the workflow ends with an approved verification report. Landed cost, ERP exports, outbound email, and the transitaire workspace are deferred.

External testers receive invitations and sign in with Supabase Auth to upload their own synthetic documents. Each tester has a private workspace and can review and approve its reports. Shared workspaces and separate approver roles can follow when the workflow requires them.
