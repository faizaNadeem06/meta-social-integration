from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from knowledge.models import KnowledgeDocument
from knowledge.serializers import KnowledgeChatSerializer, KnowledgeDocumentSerializer
from knowledge.services.process import process_document, remove_document
from knowledge.services.rag import answer


ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt", ".md"}


class KnowledgeDocumentListCreateView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        docs = KnowledgeDocument.objects.filter(user=request.user)
        return Response(KnowledgeDocumentSerializer(docs, many=True).data)

    def post(self, request):
        upload = request.FILES.get("file")
        if not upload:
            return Response(
                {"detail": "file is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        name = upload.name or "document"
        ext = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if ext not in ALLOWED_EXTENSIONS:
            return Response(
                {
                    "detail": (
                        f"Unsupported file type '{ext}'. "
                        "Upload PDF, DOCX, TXT, or MD."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        doc = KnowledgeDocument.objects.create(
            user=request.user,
            filename=name,
            file=upload,
            status=KnowledgeDocument.STATUS_PENDING,
        )
        # Process synchronously for learning simplicity
        process_document(doc.id)
        doc.refresh_from_db()
        code = (
            status.HTTP_201_CREATED
            if doc.status == KnowledgeDocument.STATUS_READY
            else status.HTTP_201_CREATED
        )
        return Response(KnowledgeDocumentSerializer(doc).data, status=code)


class KnowledgeDocumentDetailView(APIView):
    def delete(self, request, document_id: int):
        try:
            doc = KnowledgeDocument.objects.get(pk=document_id, user=request.user)
        except KnowledgeDocument.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        remove_document(doc)
        return Response(status=status.HTTP_204_NO_CONTENT)


class KnowledgeChatView(APIView):
    def post(self, request):
        serializer = KnowledgeChatSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = answer(
            serializer.validated_data["message"],
            user_id=request.user.id,
        )
        return Response(
            {
                "answer": result["answer"],
                "sources": [
                    {
                        "filename": s.get("filename"),
                        "score": s.get("score"),
                        "document_id": s.get("document_id"),
                    }
                    for s in result.get("sources") or []
                ],
                "error": result.get("error"),
            }
        )


class KnowledgeReprocessView(APIView):
    def post(self, request, document_id: int):
        try:
            doc = KnowledgeDocument.objects.get(pk=document_id, user=request.user)
        except KnowledgeDocument.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        process_document(doc.id)
        doc.refresh_from_db()
        return Response(KnowledgeDocumentSerializer(doc).data)
